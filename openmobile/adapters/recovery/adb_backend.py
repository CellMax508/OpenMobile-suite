"""Backend de recuperación basado en ADB (modo recovery y sideload).

Detección pura a partir de los identificadores del dispositivo; la ejecución
real de comandos la orquesta el servicio de recuperación.
"""

from __future__ import annotations

from dataclasses import dataclass

from openmobile.adapters.recovery.tool_locator import locate_tool
from openmobile.core.recovery.models import (
    RecoveryCapability,
    RecoveryCapabilityState,
    RecoveryMode,
)


@dataclass(frozen=True)
class AdbRecoveryResult:
    """Resultado de una operación de recuperación vía ADB."""

    ok: bool
    action: str
    result: str
    details: str | None = None


class AdbRecoveryBackend:
    """Recuperación mediante ADB en modo recovery (sideload, wipe, reinicio)."""

    tool_name = "adb"

    def __init__(self) -> None:
        self._tool = locate_tool(self.tool_name)

    def detect(
        self,
        vendor_id: str | None = None,
        product_id: str | None = None,
        product_name: str | None = None,
        serial: str | None = None,
    ) -> RecoveryMode | None:
        """Devuelve el modo de recuperación si el dispositivo califica para ADB."""
        # Cualquier dispositivo Android con ADB disponible entra en modo recovery.
        if vendor_id and product_id:
            from openmobile.core.vendors import is_android_vendor

            if is_android_vendor(vendor_id):
                return RecoveryMode.ANDROID_RECOVERY
        return None

    def capability(self) -> RecoveryCapability:
        return RecoveryCapability(
            name="Recuperación vía ADB (sideload / reinicio)",
            state=RecoveryCapabilityState.DEFINIDO,
            detail="Implementado con adb del sistema; no verificado con hardware en esta versión.",
            tool=self.tool_name,
        )

    def tool_available(self) -> bool:
        return self._tool.available

    def build_sideload_args(self, zip_path: str, serial: str | None = None) -> list[str]:
        """Construye los argumentos de ``adb sideload <zip>``."""
        args = [self.tool_name]
        if serial:
            args.extend(["-s", serial])
        args.extend(["sideload", zip_path])
        return args

    def build_reboot_args(self, serial: str | None = None, bootloader: bool = False) -> list[str]:
        """Construye ``adb [-s serial] reboot [bootloader|recovery]``."""
        args = [self.tool_name]
        if serial:
            args.extend(["-s", serial])
        args.extend(["reboot", "bootloader" if bootloader else "recovery"])
        return args
