"""Backend de recuperación en modo EDL (Qualcomm / MediaTek / Unisoc).

Requiere una herramienta externa de flasheo EDL detectada en tiempo de
ejecución (no empaquetada con la suite).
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
class EdlRecoveryResult:
    """Resultado de una operación de recuperación vía EDL."""

    ok: bool
    action: str
    result: str
    details: str | None = None


class EdlRecoveryBackend:
    """Recuperación en modo EDL mediante herramienta externa."""

    tool_name = "qdl"

    def __init__(self) -> None:
        self._tool = locate_tool(self.tool_name)

    def detect(
        self,
        vendor_id: str | None = None,
        product_id: str | None = None,
        product_name: str | None = None,
        serial: str | None = None,
    ) -> RecoveryMode | None:
        """Devuelve el modo EDL si el dispositivo califica (Qualcomm/MediaTek/Unisoc)."""
        vid = vendor_id.strip().lower() if vendor_id else ""
        if vid in ("05c6", "0e8d", "1e2d"):
            return RecoveryMode.ANDROID_EDL
        return None

    def capability(self) -> RecoveryCapability:
        return RecoveryCapability(
            name="Recuperación en modo EDL Qualcomm (qdl)",
            state=RecoveryCapabilityState.REQUIERE_HERRAMIENTA_EXTERNA,
            detail="Requiere qdl instalado y programador firehose/XML del usuario (no empaquetados).",
            tool=self.tool_name,
        )

    def tool_available(self) -> bool:
        return self._tool.available

    def build_flash_args(
        self,
        xml_programmer: str,
        raw_program: str | None = None,
        serial: str | None = None,
    ) -> list[str]:
        """Construye ``qdl <programador_firehose> <rawprogram.xml>``.

        ``qdl`` no acepta selección por serial; con varios dispositivos EDL
        conectados hay que operar manualmente. Requiere programador y XML.
        """
        if not raw_program:
            raise ValueError("Se requiere raw_program (rawprogram.xml) para flashear con qdl")
        return [self.tool_name, xml_programmer, raw_program]

    def build_info_args(self, serial: str | None = None) -> list[str]:
        """qdl no ofrece lectura de información del dispositivo."""
        raise ValueError("qdl no soporta la acción info")
