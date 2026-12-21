"""Backend de recuperación basado en fastboot (flasheo de particiones)."""

from __future__ import annotations

from dataclasses import dataclass

from openmobile.adapters.recovery.tool_locator import locate_tool
from openmobile.core.recovery.models import (
    RecoveryCapability,
    RecoveryCapabilityState,
    RecoveryMode,
)


@dataclass(frozen=True)
class FastbootRecoveryResult:
    """Resultado de una operación de recuperación vía fastboot."""

    ok: bool
    action: str
    result: str
    details: str | None = None


class FastbootRecoveryBackend:
    """Recuperación mediante fastboot (desbloqueo y flasheo de particiones)."""

    tool_name = "fastboot"

    def __init__(self) -> None:
        self._tool = locate_tool(self.tool_name)

    def detect(
        self,
        vendor_id: str | None = None,
        product_id: str | None = None,
        product_name: str | None = None,
        serial: str | None = None,
    ) -> RecoveryMode | None:
        """Devuelve el modo fastboot si el dispositivo califica."""
        # Cualquier dispositivo Android detectable por fastboot entra en este modo.
        if vendor_id and product_id:
            from openmobile.core.vendors import is_android_vendor

            if is_android_vendor(vendor_id):
                return RecoveryMode.ANDROID_FASTBOOT
        return None

    def capability(self) -> RecoveryCapability:
        return RecoveryCapability(
            name="Recuperación vía fastboot (flasheo de particiones)",
            state=RecoveryCapabilityState.DEFINIDO,
            detail="Implementado con fastboot del sistema; no verificado con hardware en esta versión.",
            tool=self.tool_name,
        )

    def tool_available(self) -> bool:
        return self._tool.available

    def build_flash_args(
        self,
        partition: str,
        image_path: str,
        serial: str | None = None,
    ) -> list[str]:
        """Construye ``fastboot [-s serial] flash <partition> <image>``."""
        args = [self.tool_name]
        if serial:
            args.extend(["-s", serial])
        args.extend(["flash", partition, image_path])
        return args

    def build_update_args(self, zip_path: str, serial: str | None = None) -> list[str]:
        """Construye ``fastboot [-s serial] update <zip>``."""
        args = [self.tool_name]
        if serial:
            args.extend(["-s", serial])
        args.extend(["update", zip_path])
        return args

    def build_unlock_args(self, serial: str | None = None) -> list[str]:
        """Construye ``fastboot [-s serial] flashing unlock`` (si el OEM lo permite).

        Advertencia: esto puede borrar datos y anular la garantía. El servicio
        de recuperación debe exigir confirmación tipada antes de ejecutarlo.
        """
        args = [self.tool_name]
        if serial:
            args.extend(["-s", serial])
        args.extend(["flashing", "unlock"])
        return args

    def build_reboot_args(self, serial: str | None = None, bootloader: bool = False) -> list[str]:
        """Construye ``fastboot [-s serial] reboot`` (opcional al bootloader)."""
        args = [self.tool_name]
        if serial:
            args.extend(["-s", serial])
        args.append("reboot-bootloader" if bootloader else "reboot")
        return args

    def build_wipe_args(self, serial: str | None = None) -> list[str]:
        """Construye ``fastboot [-s serial] -w`` (borra userdata y cache)."""
        args = [self.tool_name]
        if serial:
            args.extend(["-s", serial])
        args.append("-w")
        return args

    def build_devices_args(self) -> list[str]:
        """Construye ``fastboot devices``."""
        return [self.tool_name, "devices"]
