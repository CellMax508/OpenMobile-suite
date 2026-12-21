"""Backend de recuperación en modo download (Samsung Odin / LGUP).

Requiere una herramienta externa de flasheo en modo download detectada en
tiempo de ejecución (no empaquetada con la suite).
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
class DownloadRecoveryResult:
    """Resultado de una operación de recuperación en modo download."""

    ok: bool
    action: str
    result: str
    details: str | None = None


class DownloadRecoveryBackend:
    """Recuperación en modo download (Samsung Odin / LGUP)."""

    tool_name = "heimdall"

    def __init__(self) -> None:
        self._tool = locate_tool(self.tool_name)

    def detect(
        self,
        vendor_id: str | None = None,
        product_id: str | None = None,
        product_name: str | None = None,
        serial: str | None = None,
    ) -> RecoveryMode | None:
        """Devuelve el modo download si el dispositivo califica (Samsung/LG)."""
        vid = vendor_id.strip().lower() if vendor_id else ""
        if vid in ("04e8", "1004"):
            return RecoveryMode.ANDROID_DOWNLOAD
        return None

    def capability(self) -> RecoveryCapability:
        return RecoveryCapability(
            name="Recuperación en modo download (Samsung / LG)",
            state=RecoveryCapabilityState.REQUIERE_HERRAMIENTA_EXTERNA,
            detail="Requiere herramienta externa de flasheo en modo download (no empaquetada).",
            tool=self.tool_name,
        )

    def tool_available(self) -> bool:
        return self._tool.available

    def build_flash_args(
        self,
        image_path: str,
        partition: str | None = None,
        serial: str | None = None,
    ) -> list[str]:
        """Construye ``heimdall flash --<PARTICIÓN> <imagen>``.

        Heimdall no permite seleccionar por serial: si hay varios dispositivos
        conectados la ejecución debe hacerse manualmente. Requiere partición.
        """
        if not partition:
            raise ValueError("Se requiere partition para flashear con heimdall")
        return [self.tool_name, "flash", f"--{partition.upper()}", image_path]

    def build_info_args(self, serial: str | None = None) -> list[str]:
        """Construye ``heimdall detect`` (detección real en modo download)."""
        return [self.tool_name, "detect"]
