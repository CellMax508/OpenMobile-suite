"""Servicio de recuperación (unbricking) asistido de OpenMobile Suite.

Orquesta el diagnóstico, la planificación y la ejecución de acciones de
recuperación sobre dispositivos Android (todos los fabricantes) e iPhone (iOS).

Toda ejecución real de comandos pasa por ``CommandRunner``; nada se simula en
producción. La suite nunca saltea FRP, iCloud, Activation Lock ni firma de IPSW.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from pathlib import Path

from openmobile.adapters.commands import CommandRunner, run_command
from openmobile.adapters.recovery import (
    AdbRecoveryBackend,
    DownloadRecoveryBackend,
    EdlRecoveryBackend,
    FastbootRecoveryBackend,
    IosRecoveryBackend,
)
from openmobile.core.device import DetectedDevice
from openmobile.core.recovery.models import (
    DeviceProfile,
    RecoveryCapability,
    RecoveryCapabilityState,
    RecoveryMode,
    RecoveryPlan,
    RecoveryResult,
)
from openmobile.core.recovery.profiles import (
    GENERIC_ANDROID_CAPS,
    DeviceProfileEntry,
    classify_recovery_mode,
    profile_for_vid_pid,
)
from openmobile.services.audit_service import AuditService
from openmobile.services.device_service import DeviceService

logger = logging.getLogger(__name__)


class RecoveryService:
    """Orquesta diagnóstico, planificación y ejecución de recuperación."""

    # Acciones destructivas que requieren confirmación tipada antes de ejecutar.
    _DESTRUCTIVE_ACTIONS = frozenset({"wipe", "sideload", "flash", "update", "unlock"})

    def __init__(
        self,
        device_service: DeviceService,
        audit: AuditService,
        adb: AdbRecoveryBackend,
        fastboot: FastbootRecoveryBackend,
        edl: EdlRecoveryBackend,
        download: DownloadRecoveryBackend,
        ios: IosRecoveryBackend,
        runner: CommandRunner = run_command,
    ) -> None:
        self._device_service = device_service
        self._audit = audit
        self._runner = runner
        self._backends: dict[RecoveryMode, object] = {
            RecoveryMode.ANDROID_RECOVERY: adb,
            RecoveryMode.ANDROID_FASTBOOT: fastboot,
            RecoveryMode.ANDROID_EDL: edl,
            RecoveryMode.ANDROID_DOWNLOAD: download,
            RecoveryMode.IOS_RECOVERY: ios,
            RecoveryMode.IOS_DFU: ios,
        }
        self._adb = adb
        self._fastboot = fastboot
        self._edl = edl
        self._download = download
        self._ios = ios

    # ------------------------------------------------------------------
    # Diagnóstico y planificación
    # ------------------------------------------------------------------

    def diagnose(self, device: DetectedDevice) -> RecoveryPlan:
        """Construye un plan de recuperación para un dispositivo detectado.

        La clasificación es pura (sin ejecutar comandos): usa transporte,
        VID/PID y nombre de producto. El servicio completa la detección real
        al ejecutar.
        """
        mode = classify_recovery_mode(
            device.transport,
            device.vendor_id,
            device.product_id,
            device.product,
            device.serial,
        )
        profile_entry = profile_for_vid_pid(device.vendor_id, device.product_id)
        capabilities = self._capabilities_for(mode, profile_entry)

        steps = self._build_steps(mode, device)
        requires_external = any(
            c.state == RecoveryCapabilityState.REQUIERE_HERRAMIENTA_EXTERNA
            for c in capabilities
        )
        executable_states = (
            RecoveryCapabilityState.VERIFICADO,
            RecoveryCapabilityState.DEFINIDO,
            RecoveryCapabilityState.REQUIERE_HERRAMIENTA_EXTERNA,
        )
        can_recover = any(c.state in executable_states for c in capabilities)
        # Solo se puede ejecutar si el backend del modo y su herramienta existen.
        if can_recover and not self._tool_available_for_mode(mode):
            can_recover = False
        # iOS: solo diagnóstico y guía oficial, la suite no recupera iPhone.
        if mode in (RecoveryMode.IOS_RECOVERY, RecoveryMode.IOS_DFU):
            can_recover = False

        confidence = 0.9 if profile_entry is not None else 0.5
        if mode == RecoveryMode.UNKNOWN:
            confidence = 0.2

        device_profile = DeviceProfile(
            vendor=profile_entry.vendor if profile_entry else device.manufacturer,
            model=device.model,
            vid=device.vendor_id,
            pid=device.product_id,
            transport=device.transport,
            recovery_mode=mode,
            confidence=confidence,
        )

        warning = self._build_warning(mode, capabilities, device)

        return RecoveryPlan(
            device_profile=device_profile,
            capabilities=capabilities,
            steps=steps,
            can_recover=can_recover,
            requires_external_tool=requires_external,
            warning=warning,
        )

    def frp_status(self, device: DetectedDevice) -> str:
        """Devuelve el estado de FRP: ``'activo'``, ``'desconocido'`` o ``'no_aplica'``.

        La suite nunca saltea FRP. Este método solo informa el estado conocido;
        en modos de recuperación no se puede consultar FRP sin acceso ADB al
        sistema booteado, por lo que se reporta como desconocido.
        """
        if device.transport == "adb" and device.state == "device":
            return "desconocido"
        return "desconocido"

    def _capabilities_for(
        self,
        mode: RecoveryMode,
        profile_entry: DeviceProfileEntry | None,
    ) -> tuple[RecoveryCapability, ...]:
        """Capacidad correspondiente al modo detectado; genérica si es Android."""
        if profile_entry is not None:
            capability = profile_entry.capabilities.get(mode)
            if capability is not None:
                return (capability,)
        if mode in (RecoveryMode.ANDROID_FASTBOOT, RecoveryMode.ANDROID_RECOVERY):
            return (GENERIC_ANDROID_CAPS[mode],)
        return ()

    def _tool_available_for_mode(self, mode: RecoveryMode) -> bool:
        backend = self._backends.get(mode)
        if backend is None or isinstance(backend, IosRecoveryBackend):
            return False
        checker = getattr(backend, "tool_available", None)
        return bool(checker()) if callable(checker) else False

    def tool_available_for_plan(self, plan: RecoveryPlan) -> bool:
        """True si el modo del plan tiene backend ejecutable y herramienta presente."""
        if not plan.capabilities:
            return False
        if all(
            c.state
            in (
                RecoveryCapabilityState.SOLO_GUIA,
                RecoveryCapabilityState.NO_SOPORTADO,
            )
            for c in plan.capabilities
        ):
            return False
        return self._tool_available_for_mode(plan.device_profile.recovery_mode)

    # ------------------------------------------------------------------
    # Ejecución
    # ------------------------------------------------------------------

    def execute(
        self,
        plan: RecoveryPlan,
        action: str,
        confirmation_callback: Callable[[str], bool],
        *,
        serial: str | None = None,
        zip_path: str | None = None,
        image_path: str | None = None,
        partition: str | None = None,
        bootloader: bool = False,
        xml_programmer: str | None = None,
        raw_program: str | None = None,
        ipsw_path: str | None = None,
    ) -> RecoveryResult:
        """Ejecuta una acción de recuperación sobre el dispositivo.

        Requiere confirmación tipada para acciones destructivas
        (wipe, sideload, flash, update, unlock). Nunca ejecuta si la herramienta
        externa no está disponible, si el modo es solo guía o si los archivos
        requeridos no existen.
        """
        mode = plan.device_profile.recovery_mode
        target = serial or plan.device_profile.model or plan.device_profile.vid or "desconocido"

        if not plan.capabilities or all(
            c.state
            in (
                RecoveryCapabilityState.SOLO_GUIA,
                RecoveryCapabilityState.NO_SOPORTADO,
            )
            for c in plan.capabilities
        ):
            result = RecoveryResult(
                ok=False,
                action=action,
                target=target,
                result="error",
                details="Este modo solo ofrece diagnóstico y guía oficial; no se ejecutan acciones.",
            )
            self._audit.log("recovery_execute", "error", target=target, details=result.details)
            return result

        backend = self._backends.get(mode)
        if backend is None:
            result = RecoveryResult(
                ok=False,
                action=action,
                target=target,
                result="error",
                details=f"No hay backend para el modo {mode.value}",
            )
            self._audit.log("recovery_execute", "error", target=target, details=result.details)
            return result

        if isinstance(backend, IosRecoveryBackend):
            result = RecoveryResult(
                ok=False,
                action=action,
                target=target,
                result="error",
                details=(
                    "iOS solo admite diagnóstico y guía oficial; la suite no flashea, "
                    "no restaura y no saltea bloqueos."
                ),
            )
            self._audit.log("recovery_execute", "error", target=target, details=result.details)
            return result

        # Verificar disponibilidad de la herramienta externa cuando aplica.
        if hasattr(backend, "tool_available") and not backend.tool_available():
            tool = getattr(backend, "tool_name", "desconocida")
            result = RecoveryResult(
                ok=False,
                action=action,
                target=target,
                result="error",
                details=f"Herramienta externa no disponible para {mode.value}: {tool}",
            )
            self._audit.log(
                "recovery_execute",
                "error",
                target=target,
                details=result.details,
            )
            return result

        # Validar archivos y construir el comando antes de pedir confirmación.
        try:
            digest_details = self._validate_inputs(
                backend,
                action,
                zip_path=zip_path,
                image_path=image_path,
                xml_programmer=xml_programmer,
                raw_program=raw_program,
            )
            cmd = self._build_command(
                backend,
                action,
                serial=serial,
                zip_path=zip_path,
                image_path=image_path,
                partition=partition,
                bootloader=bootloader,
                xml_programmer=xml_programmer,
                raw_program=raw_program,
            )
        except ValueError as exc:
            self._audit.log("recovery_execute", "error", target=target, details=str(exc))
            return RecoveryResult(
                ok=False,
                action=action,
                target=target,
                result="error",
                details=str(exc),
            )

        # Confirmación tipada para acciones destructivas.
        if action in self._DESTRUCTIVE_ACTIONS:
            expected = self._confirmation_text(serial, target)
            if not confirmation_callback(expected):
                self._audit.log("recovery_execute", "cancelled", target=target, details=action)
                return RecoveryResult(
                    ok=False,
                    action=action,
                    target=target,
                    result="cancelled",
                    details="Operación cancelada por el usuario.",
                )

        logger.info("Ejecutando recuperación: %s", " ".join(cmd))
        result_cmd = self._runner(cmd, timeout=600.0)

        res_str = "ok" if result_cmd.ok else "error"
        details = (
            result_cmd.stdout
            if result_cmd.ok
            else (result_cmd.error or result_cmd.stderr or "sin detalles")
        )
        audit_details = f"{action}"
        if digest_details:
            audit_details += f"; {digest_details}"
        if details:
            audit_details += f": {details[:1500]}"
        self._audit.log(
            "recovery_execute",
            res_str,
            target=target,
            details=audit_details,
        )

        return RecoveryResult(
            ok=result_cmd.ok,
            action=action,
            target=target,
            result=res_str,
            details=details,
        )

    def ipsw_hint(self, ipsw_path: str) -> str:
        """Devuelve la advertencia sobre IPSW firmado por Apple (solo iOS)."""
        return self._ios.verify_ipsw_signature_hint(ipsw_path)

    # ------------------------------------------------------------------
    # Helpers internos
    # ------------------------------------------------------------------

    def _validate_inputs(
        self,
        backend: object,
        action: str,
        *,
        zip_path: str | None,
        image_path: str | None,
        xml_programmer: str | None,
        raw_program: str | None,
    ) -> str:
        """Valida que existan los archivos requeridos y devuelve sus SHA-256."""
        digests: list[str] = []
        if action in ("sideload", "update"):
            digests.append(f"zip={self._check_file(zip_path, 'archivo ZIP')}")
        elif action == "flash":
            if isinstance(backend, EdlRecoveryBackend):
                digests.append(
                    f"programador={self._check_file(xml_programmer, 'programador firehose')}"
                )
                digests.append(
                    f"rawprogram={self._check_file(raw_program, 'rawprogram.xml')}"
                )
            elif isinstance(backend, (FastbootRecoveryBackend, DownloadRecoveryBackend)):
                digests.append(f"imagen={self._check_file(image_path, 'imagen')}")
            else:
                raise ValueError("La acción flash no está soportada por este modo")
        return "; ".join(digests)

    @staticmethod
    def _check_file(path: str | None, label: str) -> str:
        """Comprueba que ``path`` es un archivo existente y devuelve su SHA-256."""
        if not path:
            raise ValueError(f"Se requiere {label}")
        file_path = Path(path)
        if not file_path.is_file():
            raise ValueError(f"{label} no existe o no es un archivo: {path}")
        digest = hashlib.sha256()
        try:
            with file_path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
        except OSError as exc:
            raise ValueError(f"No se pudo leer {label} ({path}): {exc}") from exc
        return digest.hexdigest()

    def _build_command(
        self,
        backend: object,
        action: str,
        *,
        serial: str | None,
        zip_path: str | None,
        image_path: str | None,
        partition: str | None,
        bootloader: bool,
        xml_programmer: str | None,
        raw_program: str | None,
    ) -> list[str]:
        """Construye la lista de argumentos del comando para el backend dado."""
        if isinstance(backend, AdbRecoveryBackend):
            if action == "sideload":
                if not zip_path:
                    raise ValueError("Se requiere zip_path para sideload")
                return backend.build_sideload_args(zip_path, serial=serial)
            if action == "wipe":
                raise ValueError(
                    "El modo recovery ADB no ejecuta wipe automático: use el menú "
                    "de recovery del dispositivo o fastboot -w."
                )
            if action == "reboot":
                return backend.build_reboot_args(serial=serial, bootloader=bootloader)
            raise ValueError(f"Acción no soportada por ADB: {action}")

        if isinstance(backend, FastbootRecoveryBackend):
            if action == "flash":
                if not partition or not image_path:
                    raise ValueError("Se requieren partition e image_path para flash")
                return backend.build_flash_args(partition, image_path, serial=serial)
            if action == "update":
                if not zip_path:
                    raise ValueError("Se requiere zip_path para update")
                return backend.build_update_args(zip_path, serial=serial)
            if action == "unlock":
                return backend.build_unlock_args(serial=serial)
            if action == "wipe":
                return backend.build_wipe_args(serial=serial)
            if action == "reboot":
                return backend.build_reboot_args(serial=serial, bootloader=bootloader)
            if action == "devices":
                return backend.build_devices_args()
            raise ValueError(f"Acción no soportada por fastboot: {action}")

        if isinstance(backend, EdlRecoveryBackend):
            if action == "flash":
                if not xml_programmer or not raw_program:
                    raise ValueError(
                        "Se requieren xml_programmer y raw_program para flash EDL con qdl"
                    )
                return backend.build_flash_args(
                    xml_programmer, raw_program=raw_program, serial=serial
                )
            raise ValueError(f"Acción no soportada por EDL: {action}")

        if isinstance(backend, DownloadRecoveryBackend):
            if action == "flash":
                if not image_path or not partition:
                    raise ValueError(
                        "Se requieren image_path y partition para flash en modo download"
                    )
                return backend.build_flash_args(image_path, partition=partition, serial=serial)
            if action == "info":
                return backend.build_info_args(serial=serial)
            raise ValueError(f"Acción no soportada por modo download: {action}")

        if isinstance(backend, IosRecoveryBackend):
            # iOS nunca ejecuta comandos de flasheo.
            raise ValueError("iOS no soporta ejecución de acciones de flasheo")

        raise ValueError(f"Backend desconocido: {type(backend).__name__}")

    def _confirmation_text(self, serial: str | None, target: str) -> str:
        """Texto exacto que el usuario debe escribir para confirmar una acción destructiva."""
        return f"CONFIRMAR RECUPERACION {serial or target or 'dispositivo'}"

    def _build_steps(
        self, mode: RecoveryMode, device: DetectedDevice
    ) -> tuple[str, ...]:
        """Construye los pasos guiados del asistente de recuperación."""
        vendor = device.manufacturer or "desconocido"
        model = device.model or "desconocido"

        if mode == RecoveryMode.ANDROID_RECOVERY:
            return (
                f"1. Verifique que {vendor} {model} esté en modo recovery (ADB).",
                "2. Seleccione el archivo ZIP de actualización para sideload.",
                "3. Confirme la operación escribiendo el texto requerido.",
                "4. La suite ejecutará adb sideload y registrará el resultado en auditoría.",
                "5. Para borrar datos use el menú de recovery del dispositivo o fastboot -w.",
            )
        if mode == RecoveryMode.ANDROID_FASTBOOT:
            return (
                f"1. Verifique que {vendor} {model} esté en modo fastboot.",
                "2. Seleccione la partición y la imagen a flashear (o ZIP para update).",
                "3. Confirme el flasheo escribiendo el texto requerido.",
                "4. La suite ejecutará fastboot y registrará el resultado en auditoría.",
                "Advertencia: wipe y desbloqueo de bootloader borran datos y pueden anular la garantía.",
            )
        if mode == RecoveryMode.ANDROID_EDL:
            if vendor in ("MediaTek", "Unisoc"):
                return (
                    f"1. {vendor} {model} detectado en modo BROM/preloader/descarga.",
                    "2. Esta suite solo ofrece detección y guía oficial para este modo.",
                    "3. Use la herramienta oficial del fabricante o un servicio técnico autorizado.",
                    "4. Instalar mtkclient/spd_dump y ejecutarlos queda fuera de la app.",
                )
            return (
                f"1. Verifique que {vendor} {model} esté en modo EDL Qualcomm (VID 05c6/PID 9008).",
                "2. Instale qdl en el sistema; la suite no lo empaqueta.",
                "3. Seleccione el programador firehose y el archivo rawprogram.xml.",
                "4. Confirme el flasheo EDL escribiendo el texto requerido.",
            )
        if mode == RecoveryMode.ANDROID_DOWNLOAD:
            if vendor == "LG":
                return (
                    f"1. {vendor} {model} detectado en modo download.",
                    "2. LGUP no tiene CLI libre integrada; la suite solo ofrece guía.",
                    "3. Use LGUP oficial o un servicio técnico autorizado.",
                )
            return (
                f"1. Verifique que {vendor} {model} esté en modo download Samsung.",
                "2. Instale heimdall en el sistema; la suite no empaqueta Odin ni Heimdall.",
                "3. Seleccione la partición y la imagen a flashear.",
                "4. Confirme el flasheo escribiendo el texto requerido.",
            )
        if mode == RecoveryMode.IOS_RECOVERY:
            return (
                "1. iPhone detectado en modo recuperación (VID Apple 05ac).",
                "2. La suite solo diagnostica y ofrece guía oficial; no flashea ni restaura iPhone.",
                "3. Use un IPSW firmado por Apple obtenido por usted de canales oficiales.",
                "4. Consulte la guía de recuperación de Apple para restaurar el dispositivo.",
            )
        if mode == RecoveryMode.IOS_DFU:
            return (
                "1. iPhone detectado en modo DFU (VID Apple 05ac).",
                "2. La suite solo diagnostica y ofrece guía oficial; no flashea ni restaura iPhone.",
                "3. Use un IPSW firmado por Apple obtenido por usted de canales oficiales.",
                "4. Consulte la guía de recuperación de Apple para salir del modo DFU.",
            )
        return (
            "1. Modo de recuperación no identificado.",
            "2. Conecte el dispositivo y vuelva a escanear desde Dispositivos.",
            "3. Si el modo es desconocido, la suite no ofrece recuperación asistida.",
        )

    def _build_warning(
        self,
        mode: RecoveryMode,
        capabilities: tuple[RecoveryCapability, ...],
        device: DetectedDevice,
    ) -> str:
        """Construye el mensaje de advertencia del plan de recuperación."""
        parts: list[str] = []

        if mode in (RecoveryMode.IOS_RECOVERY, RecoveryMode.IOS_DFU):
            parts.append(
                "iOS: solo detección y guía oficial. La suite no flashea, no restaura "
                "y no saltea el bloqueo de activación ni la firma de IPSW. El IPSW debe "
                "ser firmado por Apple y proporcionado por el usuario."
            )
            return " ".join(parts)

        # FRP: siempre diagnóstico, nunca bypass.
        frp = self.frp_status(device)
        parts.append(
            f"Estado de FRP: {frp}. La suite nunca saltea FRP ni antirrobo; "
            "solo guía oficial con la cuenta autorizada o servicio técnico."
        )

        if not capabilities:
            parts.append("No hay capacidades registradas para este VID/PID.")
            return " ".join(parts)

        for cap in capabilities:
            if cap.state == RecoveryCapabilityState.REQUIERE_HERRAMIENTA_EXTERNA:
                parts.append(
                    f"{cap.name}: requiere herramienta externa ({cap.tool}) no empaquetada."
                )
            elif cap.state == RecoveryCapabilityState.SOLO_GUIA:
                parts.append(f"{cap.name}: solo guía oficial, sin ejecución de herramientas.")
            elif cap.state == RecoveryCapabilityState.DEFINIDO:
                parts.append(f"{cap.name}: definido en la suite (sin verificación con hardware).")

        executable = any(
            c.state
            in (
                RecoveryCapabilityState.DEFINIDO,
                RecoveryCapabilityState.VERIFICADO,
                RecoveryCapabilityState.REQUIERE_HERRAMIENTA_EXTERNA,
            )
            for c in capabilities
        )
        if executable and not self._tool_available_for_mode(mode):
            tool = capabilities[0].tool or "necesaria"
            parts.append(f"Herramienta requerida no disponible en PATH: {tool}.")

        if any(
            c.state
            in (
                RecoveryCapabilityState.DEFINIDO,
                RecoveryCapabilityState.VERIFICADO,
            )
            for c in capabilities
        ):
            parts.append(
                "Las acciones destructivas requieren confirmación tipada; verifique modelo "
                "y firmware antes de continuar."
            )

        return " ".join(parts)
