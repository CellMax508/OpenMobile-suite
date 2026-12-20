"""Abstracción de plataforma: detección de SO, rutas y ejecutables por sistema operativo.

Centraliza todo lo que difiere entre Linux y Windows para que el resto del
código no contenga condicionales de plataforma dispersos. Todas las funciones
son puras y no tienen efectos de lado, lo que facilita su prueba unitaria
mediante monkeypatch de ``sys.platform`` y las variables de entorno.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def is_linux() -> bool:
    """True si se ejecuta sobre Linux."""
    return sys.platform.startswith("linux")


def is_windows() -> bool:
    """True si se ejecuta sobre Windows."""
    return sys.platform == "win32"


def is_macos() -> bool:
    """True si se ejecuta sobre macOS."""
    return sys.platform == "darwin"


def windows_version() -> tuple[int, int, int] | None:
    """Devuelve (major, minor, build) de Windows o None si no es Windows."""
    if not is_windows():
        return None
    try:
        import platform

        version = platform.version()
        parts = version.split(".")
        return int(parts[0]), int(parts[1]), int(parts[2]) if len(parts) > 2 else 0
    except (ValueError, IndexError):
        return None


def is_windows_legacy() -> bool:
    """True si es Windows anterior a Windows 10 (< 10.0), no soportado."""
    if not is_windows():
        return False
    version = windows_version()
    if version is None:
        return False
    return version[0] < 10


def unsupported_windows_message() -> str:
    """Mensaje claro para Windows 7/8/8.1 (no soportados)."""
    version = windows_version()
    version_str = ".".join(str(p) for p in version) if version else "desconocida"
    return (
        f"OpenMobile Suite no es compatible con Windows {version_str}.\n"
        "Se requiere Windows 10 (versión 1809 o posterior) o Windows 11.\n"
        "Python 3.13, PySide6 6.12 y QtPdf no admiten Windows 7 ni 8.\n"
        "Consulte docs/WINDOWS_LEGACY.md para el plan de puerto legacy separado."
    )


# Bandera CREATE_NO_WINDOW para evitar abrir consola al lanzar subprocesos en Windows.
# En Linux/macOS es 0 (no tiene efecto).
CREATE_NO_WINDOW: int = 0x00080000 if is_windows() else 0


# ---------------------------------------------------------------------------
# Nombres de ejecutables por plataforma
# ---------------------------------------------------------------------------

ADB_NAMES: tuple[str, ...] = ("adb.exe", "adb") if is_windows() else ("adb",)
FASTBOOT_NAMES: tuple[str, ...] = ("fastboot.exe", "fastboot") if is_windows() else ("fastboot",)


def _platform_tools_dir() -> Path | None:
    """Directorio platform-tools del Android SDK en Windows (si existe).

    Busca en las ubicaciones habituales de instalación del SDK de Android
    sin requerir que esté en el PATH.
    """
    if not is_windows():
        return None
    bases: list[Path] = []
    for env in ("PROGRAMW6432", "PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA", "USERPROFILE"):
        env_value = os.environ.get(env)
        if env_value:
            bases.append(Path(env_value))
    seen: set[Path] = set()
    for base in bases:
        for sub in (
            Path("platform-tools"),
            Path("Android") / Path("platform-tools"),
            Path("Android") / Path("Sdk") / Path("platform-tools"),
        ):
            candidate = base / sub
            if candidate not in seen and candidate.exists():
                seen.add(candidate)
                return candidate
    return None


def resolve_adb() -> str:
    """Devuelve la ruta del ejecutable adb: PATH primero, luego platform-tools (Windows).

    Si no se encuentra en ninguna ubicación, devuelve el nombre por defecto
    para que el llamador maneje el error de "no encontrado" de forma controlada.
    """
    for name in ADB_NAMES:
        found = shutil.which(name)
        if found:
            return found
    if is_windows():
        pt = _platform_tools_dir()
        if pt:
            for name in ADB_NAMES:
                candidate = pt / name
                if candidate.exists():
                    return str(candidate)
    return ADB_NAMES[0]


def resolve_fastboot() -> str:
    """Devuelve la ruta del ejecutable fastboot: PATH primero, luego platform-tools (Windows)."""
    for name in FASTBOOT_NAMES:
        found = shutil.which(name)
        if found:
            return found
    if is_windows():
        pt = _platform_tools_dir()
        if pt:
            for name in FASTBOOT_NAMES:
                candidate = pt / name
                if candidate.exists():
                    return str(candidate)
    return FASTBOOT_NAMES[0]


# ---------------------------------------------------------------------------
# Rutas por defecto por plataforma
# ---------------------------------------------------------------------------

APP_NAME = "openmobile-suite"


def default_data_root() -> Path:
    """Volumen de datos (HDD): /mnt/datos/... en Linux, %LOCALAPPDATA% en Windows."""
    if is_windows():
        return Path(
            os.environ.get(
                "OPENMOBILE_DATA_ROOT",
                str(Path.home() / "OpenMobileSuite" / "data"),
            )
        )
    return Path(
        os.environ.get("OPENMOBILE_DATA_ROOT", "/mnt/datos/openmobile-suite")
    )


def default_cache_dir() -> Path:
    """Caché (NVMe): ~/.cache/... en Linux, %LOCALAPPDATA% en Windows."""
    if is_windows():
        return Path(
            os.environ.get(
                "OPENMOBILE_CACHE_DIR",
                str(Path.home() / "OpenMobileSuite" / "cache"),
            )
        )
    return Path(
        os.environ.get(
            "OPENMOBILE_CACHE_DIR", str(Path.home() / ".cache" / "openmobile-suite")
        )
    )


def default_local_share() -> Path:
    """Datos locales (DB/logs): ~/.local/share en Linux, %APPDATA% en Windows."""
    if is_windows():
        return Path(
            os.environ.get(
                "OPENMOBILE_LOCAL_SHARE",
                str(Path.home() / "AppData" / "Roaming"),
            )
        )
    return Path(
        os.environ.get(
            "OPENMOBILE_LOCAL_SHARE", str(Path.home() / ".local" / "share")
        )
    )


# ---------------------------------------------------------------------------
# Nombres de archivos y lanzador por plataforma
# ---------------------------------------------------------------------------

def launcher_name() -> str:
    """Nombre del ejecutable de entrada por plataforma."""
    return "openmobile-suite.exe" if is_windows() else "openmobile-suite"


def icon_name() -> str:
    """Nombre del archivo de ícono por plataforma."""
    return "openmobile-suite.ico" if is_windows() else "openmobile-suite.svg"


def desktop_name() -> str:
    """Nombre del archivo .desktop por plataforma."""
    return "openmobile-suite.desktop"
