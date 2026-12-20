"""Identificación de fabricantes por Vendor ID USB.

La tabla cubre fabricantes habituales de dispositivos Android. Un VID
desconocido no se inventa: simplemente se devuelve ``None`` y la UI muestra
el VID/PID en crudo.
"""

from __future__ import annotations

ANDROID_VENDOR_IDS: dict[str, str] = {
    "0421": "Nokia",
    "04e8": "Samsung",
    "05c6": "Qualcomm",
    "0b05": "ASUS",
    "0bb4": "HTC",
    "0e8d": "MediaTek",
    "0fce": "Sony",
    "1004": "LG",
    "12d1": "Huawei",
    "17ef": "Lenovo",
    "18d1": "Google",
    "19d2": "ZTE",
    "22b8": "Motorola",
    "22d9": "OPPO",
    "2717": "Xiaomi",
    "2a70": "OnePlus",
    "2a96": "vivo",
    "2ae5": "Fairphone",
    "2c95": "Nothing",
    "2d95": "vivo",
    "2e79": "HMD Global",
}

# Fabricantes no Android identificables por VID USB. El VID de Apple (05ac)
# vive en esta tabla separada para que is_android_vendor("05ac") siga
# devolviendo False y no rompa el filtrado USB de Android.
APPLE_VENDOR_IDS: dict[str, str] = {
    "05ac": "Apple",
}


def normalize_vendor_id(vendor_id: str | None) -> str | None:
    """Normaliza un VID USB a cuatro dígitos hexadecimales en minúsculas."""
    if not vendor_id:
        return None
    value = vendor_id.strip().lower()
    if value.startswith("0x"):
        value = value[2:]
    return value.zfill(4) if value else None


def vendor_for_id(vendor_id: str | None) -> str | None:
    """Devuelve el fabricante asociado al VID USB, o ``None`` si es desconocido."""
    normalized = normalize_vendor_id(vendor_id)
    if normalized is None:
        return None
    return ANDROID_VENDOR_IDS.get(normalized) or APPLE_VENDOR_IDS.get(normalized)


def is_android_vendor(vendor_id: str | None) -> bool:
    """Indica si el VID pertenece a un fabricante Android conocido.

    Apple (05ac) se resuelve en ``vendor_for_id`` pero NO se considera Android:
    los dispositivos Apple USB pasan el filtrado de Android.
    """
    normalized = normalize_vendor_id(vendor_id)
    if normalized is None:
        return False
    return normalized in ANDROID_VENDOR_IDS
