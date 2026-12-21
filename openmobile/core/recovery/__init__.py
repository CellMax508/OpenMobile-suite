"""Módulo de recuperación (unbricking) asistido de OpenMobile Suite.

Contiene los modelos de dominio, el registro de perfiles por VID/PID, la
matriz de capacidades y las funciones puras de clasificación de modo de
recuperación para dispositivos Android (todos los fabricantes) e iPhone (iOS).
"""

from openmobile.core.recovery.models import (
    DeviceProfile,
    RecoveryCapability,
    RecoveryCapabilityState,
    RecoveryMode,
    RecoveryPlan,
    RecoveryResult,
)

__all__ = [
    "RecoveryCapability",
    "RecoveryCapabilityState",
    "RecoveryMode",
    "RecoveryPlan",
    "RecoveryResult",
    "DeviceProfile",
]
