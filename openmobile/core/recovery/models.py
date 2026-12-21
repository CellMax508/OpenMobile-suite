"""Modelos de dominio del módulo de recuperación (unbricking) asistido.

Todos los modelos son dataclasses inmutables (frozen) y no contienen lógica
de efectos de lado: la orquestación live en ``openmobile.services.recovery``.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class RecoveryMode(str, Enum):
    """Modo de recuperación detectado en el dispositivo."""

    ANDROID_RECOVERY = "android_recovery"  # Modo recovery de Android (volúmenes)
    ANDROID_FASTBOOT = "android_fastboot"  # Modo fastboot (bootloader)
    ANDROID_EDL = "android_edl"            # Modo EDL (Qualcomm / MediaTek / Unisoc)
    ANDROID_DOWNLOAD = "android_download"  # Modo download (Samsung Odin / LGUP)
    ANDROID_DIAG = "android_diag"          # Modo DIAG (serie de diagnóstico)
    IOS_RECOVERY = "ios_recovery"          # Modo recuperación de iOS
    IOS_DFU = "ios_dfu"                    # Modo DFU de iOS
    UNKNOWN = "unknown"                    # Modo no identificado


class RecoveryCapabilityState(str, Enum):
    """Estado de capacidad de recuperación para un fabricante/modo.

    verificado        : procedimiento probado con herramientas del sistema (adb/fastboot).
    definido          : procedimiento documentado, herramienta externa opcional.
    requiere_herramienta_externa : necesita una herramienta externa detectada en runtime.
    solo_guia         : solo diagnóstico y guía oficial, sin ejecución de herramientas.
    no_soportado      : no soportado por la suite.
    """

    VERIFICADO = "verificado"
    DEFINIDO = "definido"
    REQUIERE_HERRAMIENTA_EXTERNA = "requiere_herramienta_externa"
    SOLO_GUIA = "solo_guia"
    NO_SOPORTADO = "no_soportado"


@dataclass(frozen=True)
class DeviceProfile:
    """Perfil de dispositivo para clasificación de recuperación.

    ``serial`` se omite deliberadamente: el perfil se construye a partir de
    VID/PID/transporte/modo, nunca de datos de usuario.
    """

    vendor: str | None
    model: str | None
    vid: str | None
    pid: str | None
    transport: str
    recovery_mode: RecoveryMode
    confidence: float  # 0.0 (descuidado) a 1.0 (cierto)


@dataclass(frozen=True)
class RecoveryCapability:
    """Capacidad de recuperación de un fabricante para un modo dado."""

    name: str
    state: RecoveryCapabilityState
    detail: str
    tool: str | None = None  # herramienta externa requerida, si aplica


@dataclass(frozen=True)
class RecoveryPlan:
    """Plan de recuperación generado tras el diagnóstico."""

    device_profile: DeviceProfile
    capabilities: tuple[RecoveryCapability, ...]
    steps: tuple[str, ...]
    can_recover: bool
    requires_external_tool: bool
    warning: str


@dataclass(frozen=True)
class RecoveryResult:
    """Resultado de una acción de recuperación ejecutada."""

    ok: bool
    action: str
    target: str
    result: str  # ok / error / cancelled / limited / skipped
    details: str | None = None
