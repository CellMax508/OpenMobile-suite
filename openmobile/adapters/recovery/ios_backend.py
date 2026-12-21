"""Backend de recuperación para iPhone (iOS) en modo Recovery / DFU.

iOS solo admite diagnóstico y guía oficial: la suite nunca flashea, nunca
restaura y nunca saltea el bloqueo de activación ni la firma de IPSW. Un IPSW
firmado solo puede ser proporcionado por el usuario.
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
class IosRecoveryResult:
    """Resultado de una operación de detección de iOS (solo diagnóstico)."""

    ok: bool
    action: str
    result: str
    details: str | None = None


class IosRecoveryBackend:
    """Detección y guía oficial para iPhone en modo Recovery / DFU."""

    tool_name = None  # No hay herramienta de flasheo de iOS empaquetada ni requerida.

    def __init__(self) -> None:
        self._tool = locate_tool(self.tool_name) if self.tool_name else None

    def detect(
        self,
        vendor_id: str | None = None,
        product_id: str | None = None,
        product_name: str | None = None,
        serial: str | None = None,
    ) -> RecoveryMode | None:
        """Devuelve el modo iOS si el dispositivo califica (Apple VID)."""
        vid = vendor_id.strip().lower() if vendor_id else ""
        if vid == "05ac":
            product = (product_name or "").strip().lower()
            if "dfu" in product:
                return RecoveryMode.IOS_DFU
            return RecoveryMode.IOS_RECOVERY
        return None

    def capability(self) -> RecoveryCapability:
        return RecoveryCapability(
            name="Modo recuperación / DFU de iPhone (solo guía oficial)",
            state=RecoveryCapabilityState.SOLO_GUIA,
            detail="Solo detección y guía oficial; la suite no flashea ni restaura iPhone.",
            tool=None,
        )

    def tool_available(self) -> bool:
        """iOS no requiere herramienta externa para el diagnóstico de modo."""
        return False

    def verify_ipsw_signature_hint(self, ipsw_path: str) -> str:
        """Devuelve una pista (sin verificar criptográficamente) sobre el IPSW.

        La suite no verifica firmas de IPSW: solo Apple puede firmar un IPSW
        válido y el usuario debe obtenerlo de canales oficiales. Este método
        solo recuerda al usuario que el archivo debe ser un IPSW firmado por
        Apple y proporcionado por él mismo.
        """
        return (
            "El IPSW debe ser un archivo firmado por Apple obtenido por el usuario "
            "de canales oficiales. La suite no firma, ni verifica firmas, ni "
            "proporciona IPSW."
        )
