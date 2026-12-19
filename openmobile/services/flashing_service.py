"""Servicio de flasheo guiado con fastboot y confirmación tipada."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

from openmobile.adapters.commands import CommandRunner, run_command
from openmobile.adapters.fastboot_adapter import FastbootAdapter
from openmobile.core.firmware.model import FirmwareEntry
from openmobile.services.audit_service import AuditService

logger = logging.getLogger(__name__)


class FlashingService:
    """Orquesta el proceso de flasheo de un firmware."""

    def __init__(
        self,
        fastboot: FastbootAdapter,
        audit: AuditService,
        runner: CommandRunner = run_command,
    ) -> None:
        self._fastboot = fastboot
        self._audit = audit
        self._runner = runner

    def flash(
        self,
        entry: FirmwareEntry,
        staged_path: Path,
        device_serial: str,
        confirmation_callback: Callable[[str], bool],
    ) -> bool:
        """Realiza el flasheo de un archivo a un dispositivo.

        Requiere que el dispositivo esté en modo fastboot y que el usuario
        confirme la operación escribiendo el texto exacto.
        """
        # 1. Verificar dispositivo
        listing = self._fastboot.list_devices()
        if not listing.devices:
            self._audit.log("flash_firmware", "error", target=entry.filename, details="No hay dispositivos fastboot")
            return False

        device = next((d for d in listing.devices if d.serial == device_serial), None)
        if not device:
            self._audit.log("flash_firmware", "error", target=entry.filename, details=f"Dispositivo {device_serial} no encontrado")
            return False

        # 2. Confirmación tipada
        expected = f"CONFIRMAR FLASH {entry.filename}"
        if not confirmation_callback(expected):
            self._audit.log("flash_firmware", "cancelled", target=entry.filename)
            return False

        # 3. Flasheo real (ejemplo simplificado: flashear una partición o usar update)
        # En un escenario real, dependería del tipo de archivo (.img, .zip).
        # Por simplicidad para la ETAPA 5, asumimos 'fastboot flash boot <file>'
        # o 'fastboot update <file>' si es zip.

        cmd = [self._fastboot._executable, "-s", device_serial]
        if staged_path.suffix == ".zip":
            cmd.extend(["update", str(staged_path)])
        else:
            # Por defecto flasheamos a 'boot' como ejemplo representativo
            cmd.extend(["flash", "boot", str(staged_path)])

        result = self._runner(cmd, timeout=600.0)

        res_str = "ok" if result.ok else "error"
        details = result.stdout if result.ok else result.error
        self._audit.log("flash_firmware", res_str, target=entry.filename, details=details)

        return result.ok
