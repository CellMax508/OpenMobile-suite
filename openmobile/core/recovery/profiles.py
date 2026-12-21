"""Registro de perfiles de fabricante por VID/PID y matriz de capacidades de recuperación.

Los perfiles se construyen exclusivamente a partir de VID/PID y transporte.
Nunca se inventan capacidades: un perfil desconocido se resuelve como
``no_soportado`` y la UI lo muestra como tal.

Capacidades por estado (ver docs/RECUPERACION.md):

* ``verificado``: procedimiento comprobado con herramientas del sistema (adb/fastboot).
* ``definido``: procedimiento documentado, herramienta externa opcional detectada en runtime.
* ``requiere_herramienta_externa``: necesita una herramienta externa (no empaquetada).
* ``solo_guia``: solo diagnóstico y guía oficial, sin ejecución de herramientas.
* ``no_soportado``: no soportado por la suite.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from openmobile.core.recovery.models import (
    RecoveryCapability,
    RecoveryCapabilityState,
    RecoveryMode,
)

__all__ = [
    "ANDROID_RECOVERY_CAPS",
    "APPLE_IOS_CAPS",
    "DeviceProfileEntry",
    "GENERIC_ANDROID_CAPS",
    "LG_DOWNLOAD_CAPS",
    "MANUFACTURER_PROFILES",
    "MEDIATEK_CAPS",
    "SAMSUNG_DOWNLOAD_CAPS",
    "UNISOC_CAPS",
    "capability_matrix",
    "classify_recovery_mode",
    "profile_for_vid_pid",
]


@dataclass(frozen=True)
class DeviceProfileEntry:
    """Perfil de fabricante para clasificación y matriz de capacidades."""

    vid: str
    pid: str
    vendor: str
    # Capacidades por modo de recuperación (clave RecoveryMode -> capacidad).
    capabilities: dict[RecoveryMode, RecoveryCapability]


# ---------------------------------------------------------------------------
# Registro de perfiles por (VID, PID)
# ---------------------------------------------------------------------------
# VIDs conocidos (openmobile/core/vendors.py) y PIDs representativos de modos
# de recuperación/descarga por fabricante. Los PIDs son ilustrativos: el
# registro nunca asume que un dispositivo con ese VID/PID está necesariamente
# en modo de recuperación; solo provee la matriz de capacidades asociada.

ANDROID_RECOVERY_CAPS = {
    RecoveryMode.ANDROID_FASTBOOT: RecoveryCapability(
        name="Fastboot (desbloqueo/flasheo de particiones)",
        state=RecoveryCapabilityState.DEFINIDO,
        detail="Implementado con fastboot del sistema; no verificado con hardware en esta versión.",
        tool="fastboot",
    ),
    RecoveryMode.ANDROID_RECOVERY: RecoveryCapability(
        name="Modo recovery (sideload / reinicio desde ADB)",
        state=RecoveryCapabilityState.DEFINIDO,
        detail="Implementado con adb del sistema; no verificado con hardware en esta versión.",
        tool="adb",
    ),
}

GENERIC_ANDROID_CAPS = ANDROID_RECOVERY_CAPS

ANDROID_EDL_CAPS = {
    RecoveryMode.ANDROID_EDL: RecoveryCapability(
        name="Modo EDL Qualcomm (qdl)",
        state=RecoveryCapabilityState.REQUIERE_HERRAMIENTA_EXTERNA,
        detail="Requiere qdl instalado y programador firehose/rawprogram.xml aportados por el usuario.",
        tool="qdl",
    ),
    RecoveryMode.ANDROID_DIAG: RecoveryCapability(
        name="Modo DIAG (diagnóstico serie)",
        state=RecoveryCapabilityState.SOLO_GUIA,
        detail="Solo diagnóstico y guía oficial del fabricante.",
        tool=None,
    ),
}

MEDIATEK_CAPS = {
    RecoveryMode.ANDROID_EDL: RecoveryCapability(
        name="Modo BROM/Preloader MediaTek",
        state=RecoveryCapabilityState.SOLO_GUIA,
        detail="Detección y guía; mtkclient no se empaqueta y su uso avanzado no está integrado.",
        tool=None,
    ),
    RecoveryMode.ANDROID_FASTBOOT: RecoveryCapability(
        name="Fastboot (MediaTek)",
        state=RecoveryCapabilityState.DEFINIDO,
        detail="Implementado con fastboot del sistema; no verificado con hardware en esta versión.",
        tool="fastboot",
    ),
}

UNISOC_CAPS = {
    RecoveryMode.ANDROID_EDL: RecoveryCapability(
        name="Modo descarga Unisoc/Spreadtrum",
        state=RecoveryCapabilityState.SOLO_GUIA,
        detail="Detección y guía oficial; spd_dump/ResearchDownload no se empaquetan.",
        tool=None,
    ),
    RecoveryMode.ANDROID_FASTBOOT: RecoveryCapability(
        name="Fastboot (Unisoc)",
        state=RecoveryCapabilityState.DEFINIDO,
        detail="Implementado con fastboot del sistema; no verificado con hardware en esta versión.",
        tool="fastboot",
    ),
}

SAMSUNG_DOWNLOAD_CAPS = {
    RecoveryMode.ANDROID_DOWNLOAD: RecoveryCapability(
        name="Modo download Samsung (Heimdall)",
        state=RecoveryCapabilityState.REQUIERE_HERRAMIENTA_EXTERNA,
        detail="Requiere heimdall instalado; Odin no se empaqueta. No selectivo por serial.",
        tool="heimdall",
    ),
    RecoveryMode.ANDROID_FASTBOOT: RecoveryCapability(
        name="Fastboot",
        state=RecoveryCapabilityState.DEFINIDO,
        detail="Implementado con fastboot del sistema; no verificado con hardware en esta versión.",
        tool="fastboot",
    ),
}

LG_DOWNLOAD_CAPS = {
    RecoveryMode.ANDROID_DOWNLOAD: RecoveryCapability(
        name="Modo download LG",
        state=RecoveryCapabilityState.SOLO_GUIA,
        detail="Solo detección y guía; LGUP no tiene CLI libre integrada.",
        tool=None,
    ),
    RecoveryMode.ANDROID_FASTBOOT: RecoveryCapability(
        name="Fastboot",
        state=RecoveryCapabilityState.DEFINIDO,
        detail="Implementado con fastboot del sistema; no verificado con hardware en esta versión.",
        tool="fastboot",
    ),
}

APPLE_IOS_CAPS = {
    RecoveryMode.IOS_RECOVERY: RecoveryCapability(
        name="Modo recuperación de iOS",
        state=RecoveryCapabilityState.SOLO_GUIA,
        detail="Solo detección y guía oficial; no se flashea ni restaura iPhone.",
        tool=None,
    ),
    RecoveryMode.IOS_DFU: RecoveryCapability(
        name="Modo DFU de iOS",
        state=RecoveryCapabilityState.SOLO_GUIA,
        detail="Solo detección y guía oficial; IPSW firmado solo por el usuario.",
        tool=None,
    ),
}

MANUFACTURER_PROFILES: dict[tuple[str, str], DeviceProfileEntry] = {
    # Qualcomm (05c6) — modos EDL / fastboot
    ("05c6", "9008"): DeviceProfileEntry(
        vid="05c6",
        pid="9008",
        vendor="Qualcomm",
        capabilities=ANDROID_EDL_CAPS,
    ),
    ("05c6", "f000"): DeviceProfileEntry(
        vid="05c6",
        pid="f000",
        vendor="Qualcomm",
        capabilities=ANDROID_EDL_CAPS,
    ),
    # MediaTek (0e8d) — modo BROM/preloader (solo guía) / fastboot
    ("0e8d", "2000"): DeviceProfileEntry(
        vid="0e8d",
        pid="2000",
        vendor="MediaTek",
        capabilities=MEDIATEK_CAPS,
    ),
    # Unisoc (1e2d, 1f1a) — modo descarga (solo guía) / fastboot
    ("1e2d", "0057"): DeviceProfileEntry(
        vid="1e2d",
        pid="0057",
        vendor="Unisoc",
        capabilities=UNISOC_CAPS,
    ),
    # Samsung (04e8) — modo download / fastboot
    ("04e8", "685d"): DeviceProfileEntry(
        vid="04e8",
        pid="685d",
        vendor="Samsung",
        capabilities=SAMSUNG_DOWNLOAD_CAPS,
    ),
    ("04e8", "6860"): DeviceProfileEntry(
        vid="04e8",
        pid="6860",
        vendor="Samsung",
        capabilities=SAMSUNG_DOWNLOAD_CAPS,
    ),
    # LG (1004) — modo download (solo guía) / fastboot
    ("1004", "613e"): DeviceProfileEntry(
        vid="1004",
        pid="613e",
        vendor="LG",
        capabilities=LG_DOWNLOAD_CAPS,
    ),
    # Motorola (22b8) — fastboot / recovery
    ("22b8", "2e82"): DeviceProfileEntry(
        vid="22b8",
        pid="2e82",
        vendor="Motorola",
        capabilities=ANDROID_RECOVERY_CAPS,
    ),
    # Google (18d1) — fastboot / recovery
    ("18d1", "4ee2"): DeviceProfileEntry(
        vid="18d1",
        pid="4ee2",
        vendor="Google",
        capabilities=ANDROID_RECOVERY_CAPS,
    ),
    ("18d1", "4ee7"): DeviceProfileEntry(
        vid="18d1",
        pid="4ee7",
        vendor="Google",
        capabilities=ANDROID_RECOVERY_CAPS,
    ),
    # Xiaomi (2717) — fastboot / EDL
    ("2717", "ff48"): DeviceProfileEntry(
        vid="2717",
        pid="ff48",
        vendor="Xiaomi",
        capabilities=ANDROID_RECOVERY_CAPS,
    ),
    # OnePlus (2a70) — fastboot / recovery
    ("2a70", "ec08"): DeviceProfileEntry(
        vid="2a70",
        pid="ec08",
        vendor="OnePlus",
        capabilities=ANDROID_RECOVERY_CAPS,
    ),
    # OPPO (22d9) — fastboot / EDL
    ("22d9", "0401"): DeviceProfileEntry(
        vid="22d9",
        pid="0401",
        vendor="OPPO",
        capabilities=ANDROID_RECOVERY_CAPS,
    ),
    # Sony (0fce) — fastboot / flashmode
    ("0fce", "51bc"): DeviceProfileEntry(
        vid="0fce",
        pid="51bc",
        vendor="Sony",
        capabilities=ANDROID_RECOVERY_CAPS,
    ),
    # Nothing (2c95) — fastboot
    ("2c95", "013a"): DeviceProfileEntry(
        vid="2c95",
        pid="013a",
        vendor="Nothing",
        capabilities=ANDROID_RECOVERY_CAPS,
    ),
    # Nokia (0421) / HMD (2e79) — fastboot / recovery
    ("0421", "0667"): DeviceProfileEntry(
        vid="0421",
        pid="0667",
        vendor="Nokia",
        capabilities=ANDROID_RECOVERY_CAPS,
    ),
    ("2e79", "0001"): DeviceProfileEntry(
        vid="2e79",
        pid="0001",
        vendor="HMD Global",
        capabilities=ANDROID_RECOVERY_CAPS,
    ),
    # Apple iPhone (05ac) — recovery / DFU, solo guía
    ("05ac", "1227"): DeviceProfileEntry(
        vid="05ac",
        pid="1227",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1228"): DeviceProfileEntry(
        vid="05ac",
        pid="1228",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1220"): DeviceProfileEntry(
        vid="05ac",
        pid="1220",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1221"): DeviceProfileEntry(
        vid="05ac",
        pid="1221",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1222"): DeviceProfileEntry(
        vid="05ac",
        pid="1222",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1223"): DeviceProfileEntry(
        vid="05ac",
        pid="1223",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1224"): DeviceProfileEntry(
        vid="05ac",
        pid="1224",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1225"): DeviceProfileEntry(
        vid="05ac",
        pid="1225",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1226"): DeviceProfileEntry(
        vid="05ac",
        pid="1226",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1229"): DeviceProfileEntry(
        vid="05ac",
        pid="1229",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "122a"): DeviceProfileEntry(
        vid="05ac",
        pid="122a",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "122b"): DeviceProfileEntry(
        vid="05ac",
        pid="122b",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "122c"): DeviceProfileEntry(
        vid="05ac",
        pid="122c",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "122d"): DeviceProfileEntry(
        vid="05ac",
        pid="122d",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "122e"): DeviceProfileEntry(
        vid="05ac",
        pid="122e",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "122f"): DeviceProfileEntry(
        vid="05ac",
        pid="122f",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1230"): DeviceProfileEntry(
        vid="05ac",
        pid="1230",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1231"): DeviceProfileEntry(
        vid="05ac",
        pid="1231",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1232"): DeviceProfileEntry(
        vid="05ac",
        pid="1232",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1233"): DeviceProfileEntry(
        vid="05ac",
        pid="1233",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1234"): DeviceProfileEntry(
        vid="05ac",
        pid="1234",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1235"): DeviceProfileEntry(
        vid="05ac",
        pid="1235",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1236"): DeviceProfileEntry(
        vid="05ac",
        pid="1236",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1237"): DeviceProfileEntry(
        vid="05ac",
        pid="1237",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1238"): DeviceProfileEntry(
        vid="05ac",
        pid="1238",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "1239"): DeviceProfileEntry(
        vid="05ac",
        pid="1239",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "123a"): DeviceProfileEntry(
        vid="05ac",
        pid="123a",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "123b"): DeviceProfileEntry(
        vid="05ac",
        pid="123b",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "123c"): DeviceProfileEntry(
        vid="05ac",
        pid="123c",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "123d"): DeviceProfileEntry(
        vid="05ac",
        pid="123d",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    ("05ac", "123e"): DeviceProfileEntry(
        vid="05ac",
        pid="123e",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
    # Perfiles comodín por VID: cubren modelos/PID no listados con capacidades
    # genéricas de Android (fastboot/recovery) sin inventar modos propietarios.
    ("0421", "*"): DeviceProfileEntry(
        vid="0421",
        pid="*",
        vendor="Nokia",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("0b05", "*"): DeviceProfileEntry(
        vid="0b05",
        pid="*",
        vendor="ASUS",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("0bb4", "*"): DeviceProfileEntry(
        vid="0bb4",
        pid="*",
        vendor="HTC",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("12d1", "*"): DeviceProfileEntry(
        vid="12d1",
        pid="*",
        vendor="Huawei",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("17ef", "*"): DeviceProfileEntry(
        vid="17ef",
        pid="*",
        vendor="Lenovo",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("19d2", "*"): DeviceProfileEntry(
        vid="19d2",
        pid="*",
        vendor="ZTE",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("2a96", "*"): DeviceProfileEntry(
        vid="2a96",
        pid="*",
        vendor="vivo",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("2ae5", "*"): DeviceProfileEntry(
        vid="2ae5",
        pid="*",
        vendor="Fairphone",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("2d95", "*"): DeviceProfileEntry(
        vid="2d95",
        pid="*",
        vendor="vivo",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("05c6", "*"): DeviceProfileEntry(
        vid="05c6",
        pid="*",
        vendor="Qualcomm",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("0e8d", "*"): DeviceProfileEntry(
        vid="0e8d",
        pid="*",
        vendor="MediaTek",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("1e2d", "*"): DeviceProfileEntry(
        vid="1e2d",
        pid="*",
        vendor="Unisoc",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("04e8", "*"): DeviceProfileEntry(
        vid="04e8",
        pid="*",
        vendor="Samsung",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("1004", "*"): DeviceProfileEntry(
        vid="1004",
        pid="*",
        vendor="LG",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("18d1", "*"): DeviceProfileEntry(
        vid="18d1",
        pid="*",
        vendor="Google",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("22b8", "*"): DeviceProfileEntry(
        vid="22b8",
        pid="*",
        vendor="Motorola",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("22d9", "*"): DeviceProfileEntry(
        vid="22d9",
        pid="*",
        vendor="OPPO",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("2717", "*"): DeviceProfileEntry(
        vid="2717",
        pid="*",
        vendor="Xiaomi",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("2a70", "*"): DeviceProfileEntry(
        vid="2a70",
        pid="*",
        vendor="OnePlus",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("2c95", "*"): DeviceProfileEntry(
        vid="2c95",
        pid="*",
        vendor="Nothing",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("2e79", "*"): DeviceProfileEntry(
        vid="2e79",
        pid="*",
        vendor="HMD Global",
        capabilities=GENERIC_ANDROID_CAPS,
    ),
    ("05ac", "*"): DeviceProfileEntry(
        vid="05ac",
        pid="*",
        vendor="Apple",
        capabilities=APPLE_IOS_CAPS,
    ),
}

# PIDs de modo recuperación/DFU de Apple (rango 0x1227-0x123f cubierto arriba;
# se dejan las entradas explícitas para trazabilidad y fácil auditoría).


def profile_for_vid_pid(vid: Optional[str], pid: Optional[str]) -> Optional[DeviceProfileEntry]:
    """Devuelve el perfil para VID/PID; si no hay par exacto usa el comodín VID."""
    if not vid:
        return None
    vid_norm = vid.strip().lower()
    if pid:
        exact = MANUFACTURER_PROFILES.get((vid_norm, pid.strip().lower()))
        if exact is not None:
            return exact
    return MANUFACTURER_PROFILES.get((vid_norm, "*"))


def capability_matrix(
    vid: Optional[str], pid: Optional[str]
) -> tuple[RecoveryCapability, ...]:
    """Devuelve las capacidades de recuperación para un VID/PID.

    Retorna una tupla vacía si el par es desconocido (sin inventar capacidades).
    """
    profile = profile_for_vid_pid(vid, pid)
    if profile is None:
        return ()
    return tuple(profile.capabilities.values())


def classify_recovery_mode(
    transport: str,
    vendor_id: Optional[str] = None,
    product_id: Optional[str] = None,
    product_name: Optional[str] = None,
    serial: Optional[str] = None,
) -> RecoveryMode:
    """Clasifica el modo de recuperación a partir de transporte e identificadores USB.

    Esta función es pura: no ejecuta comandos ni toca el hardware. Usa pistas
    del nombre del producto y VID/PID para inferir el modo con un nivel de
    confianza bajo; el servicio de recuperación completa la detección real.
    """
    vendor = (vendor_id or "").strip().lower()
    product = (product_name or "").strip().lower()

    # iPhone (VID Apple) -> recovery / DFU según indicios del producto.
    if vendor == "05ac":
        if "dfu" in product:
            return RecoveryMode.IOS_DFU
        if "recovery" in product or "iphone" in product:
            return RecoveryMode.IOS_RECOVERY
        return RecoveryMode.IOS_RECOVERY

    # Cualquier Android visible por ADB está en modo recovery/sideload o
    # sistema arrancado; la suite solo actúa tras confirmación explícita.
    if transport == "adb":
        return RecoveryMode.ANDROID_RECOVERY

    # Pistas de texto en el nombre de producto cuando el transporte es USB.
    if "dfu" in product:
        return RecoveryMode.IOS_DFU
    if "fastboot" in product or "bootloader" in product:
        return RecoveryMode.ANDROID_FASTBOOT
    if "recovery" in product:
        return RecoveryMode.ANDROID_RECOVERY

    # Qualcomm EDL (VID 05c6, PIDs 9008/f000).
    if vendor == "05c6":
        if product_id in ("9008", "f000") or "edl" in product or "qhsusb" in product:
            return RecoveryMode.ANDROID_EDL
        return RecoveryMode.ANDROID_FASTBOOT

    # MediaTek EDL/preloader (VID 0e8d).
    if vendor == "0e8d":
        if product_id == "2000" or "preloader" in product or "edl" in product:
            return RecoveryMode.ANDROID_EDL
        return RecoveryMode.ANDROID_FASTBOOT

    # Unisoc (VID 1e2d).
    if vendor == "1e2d":
        return RecoveryMode.ANDROID_EDL

    # Samsung / LG download mode.
    if vendor in ("04e8", "1004"):
        if "download" in product or "odin" in product or product_id in ("685d", "6860", "613e"):
            return RecoveryMode.ANDROID_DOWNLOAD
        return RecoveryMode.ANDROID_FASTBOOT

    # Fastboot por defecto para Android.
    if transport == "fastboot":
        return RecoveryMode.ANDROID_FASTBOOT

    return RecoveryMode.UNKNOWN
