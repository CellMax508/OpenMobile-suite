"""Pruebas de la abstracción de plataforma (openmobile/core/platform_support.py).

Cubre:
- Detección de SO (Linux/Windows/macOS) mediante monkeypatch de sys.platform.
- windows_version() e is_windows_legacy().
- Mensaje de sistema no soportado para Windows < 10.
- Rutas por defecto por plataforma con env overrides OPENMOBILE_*.
- Resolución de adb/fastboot: PATH primero, platform-tools después (Windows).
- CREATE_NO_WINDOW flag por plataforma.
- Nombres de ejecutable, lanzador, ícono y .desktop por plataforma.
"""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest

import openmobile.core.platform_support as ps

# ----------------------------------------------------------------------
# Helpers para monkeypatch de plataforma
# ----------------------------------------------------------------------


def _set_platform(monkeypatch: pytest.MonkeyPatch, platform: str) -> None:
    """Fija sys.platform y reimporta el módulo para que las constantes se reevalúen."""
    monkeypatch.setattr("sys.platform", platform)
    # Forzar reevaluación de constantes de módulo (CREATE_NO_WINDOW, ADB_NAMES, etc.)
    import importlib

    importlib.reload(ps)


# ----------------------------------------------------------------------
# Detección de SO
# ----------------------------------------------------------------------


def test_is_linux_true_on_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "linux")
    assert ps.is_linux() is True
    assert ps.is_windows() is False
    assert ps.is_macos() is False


def test_is_windows_true_on_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    assert ps.is_linux() is False
    assert ps.is_windows() is True
    assert ps.is_macos() is False


def test_is_macos_true_on_macos(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "darwin")
    assert ps.is_linux() is False
    assert ps.is_windows() is False
    assert ps.is_macos() is True


# ----------------------------------------------------------------------
# Windows version / legacy
# ----------------------------------------------------------------------


def test_windows_version_returns_none_on_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "linux")
    assert ps.windows_version() is None


def test_windows_version_parses(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    monkeypatch.setattr("platform.version", lambda: "10.0.19045")
    assert ps.windows_version() == (10, 0, 19045)


def test_windows_version_invalid_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    monkeypatch.setattr("platform.version", lambda: "not.a.version")
    assert ps.windows_version() is None


def test_is_windows_legacy_false_on_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "linux")
    assert ps.is_windows_legacy() is False


def test_is_windows_legacy_false_on_windows_10(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    monkeypatch.setattr("platform.version", lambda: "10.0.19045")
    assert ps.is_windows_legacy() is False


def test_is_windows_legacy_true_on_windows_7(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    monkeypatch.setattr("platform.version", lambda: "6.1.7601")
    assert ps.is_windows_legacy() is True


def test_is_windows_legacy_true_on_windows_8(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    monkeypatch.setattr("platform.version", lambda: "6.2.9200")
    assert ps.is_windows_legacy() is True


def test_unsupported_windows_message_mentions_win10(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    monkeypatch.setattr("platform.version", lambda: "6.1.7601")
    msg = ps.unsupported_windows_message()
    assert "Windows 6.1.7601" in msg
    assert "Windows 10" in msg
    assert "docs/WINDOWS_LEGACY.md" in msg


def test_unsupported_windows_message_on_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "linux")
    msg = ps.unsupported_windows_message()
    assert "desconocida" in msg


# ----------------------------------------------------------------------
# CREATE_NO_WINDOW
# ----------------------------------------------------------------------


def test_create_no_window_zero_on_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "linux")
    assert ps.CREATE_NO_WINDOW == 0


def test_create_no_window_flag_on_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    assert ps.CREATE_NO_WINDOW == 0x00080000


# ----------------------------------------------------------------------
# Nombres de ejecutables por plataforma
# ----------------------------------------------------------------------


def test_adb_names_windows_have_exe(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    assert ps.ADB_NAMES == ("adb.exe", "adb")


def test_adb_names_linux_no_exe(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "linux")
    assert ps.ADB_NAMES == ("adb",)


def test_fastboot_names_windows_have_exe(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    assert ps.FASTBOOT_NAMES == ("fastboot.exe", "fastboot")


def test_fastboot_names_linux_no_exe(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "linux")
    assert ps.FASTBOOT_NAMES == ("fastboot",)


def test_launcher_name(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    assert ps.launcher_name() == "openmobile-suite.exe"
    _set_platform(monkeypatch, "linux")
    assert ps.launcher_name() == "openmobile-suite"


def test_icon_name(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    assert ps.icon_name() == "openmobile-suite.ico"
    _set_platform(monkeypatch, "linux")
    assert ps.icon_name() == "openmobile-suite.svg"


def test_desktop_name_same_on_all_platforms(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    assert ps.desktop_name() == "openmobile-suite.desktop"
    _set_platform(monkeypatch, "linux")
    assert ps.desktop_name() == "openmobile-suite.desktop"


# ----------------------------------------------------------------------
# Rutas por defecto por plataforma
# ----------------------------------------------------------------------


def test_default_paths_linux(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_platform(monkeypatch, "linux")
    monkeypatch.delenv("OPENMOBILE_DATA_ROOT", raising=False)
    monkeypatch.delenv("OPENMOBILE_CACHE_DIR", raising=False)
    monkeypatch.delenv("OPENMOBILE_LOCAL_SHARE", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")

    assert ps.default_data_root() == Path("/mnt/datos/openmobile-suite")
    assert ps.default_cache_dir() == tmp_path / "home" / ".cache" / "openmobile-suite"
    assert ps.default_local_share() == tmp_path / "home" / ".local" / "share"


def test_default_paths_linux_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "linux")
    monkeypatch.setenv("OPENMOBILE_DATA_ROOT", "/datos/custom")
    monkeypatch.setenv("OPENMOBILE_CACHE_DIR", "/cache/custom")
    monkeypatch.setenv("OPENMOBILE_LOCAL_SHARE", "/share/custom")

    assert ps.default_data_root() == Path("/datos/custom")
    assert ps.default_cache_dir() == Path("/cache/custom")
    assert ps.default_local_share() == Path("/share/custom")


def test_default_paths_windows(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_platform(monkeypatch, "win32")
    monkeypatch.delenv("OPENMOBILE_DATA_ROOT", raising=False)
    monkeypatch.delenv("OPENMOBILE_CACHE_DIR", raising=False)
    monkeypatch.delenv("OPENMOBILE_LOCAL_SHARE", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")

    assert ps.default_data_root() == tmp_path / "home" / "OpenMobileSuite" / "data"
    assert ps.default_cache_dir() == tmp_path / "home" / "OpenMobileSuite" / "cache"
    assert ps.default_local_share() == tmp_path / "home" / "AppData" / "Roaming"


def test_default_paths_windows_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "win32")
    monkeypatch.setenv("OPENMOBILE_DATA_ROOT", "D:\\openmobile-suite")
    monkeypatch.setenv("OPENMOBILE_CACHE_DIR", "C:\\cache")
    monkeypatch.setenv("OPENMOBILE_LOCAL_SHARE", "C:\\share")

    assert ps.default_data_root() == Path("D:\\openmobile-suite")
    assert ps.default_cache_dir() == Path("C:\\cache")
    assert ps.default_local_share() == Path("C:\\share")


# ----------------------------------------------------------------------
# Resolución de adb / fastboot
# ----------------------------------------------------------------------


def test_resolve_adb_from_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_platform(monkeypatch, "linux")
    fake_adb = tmp_path / "adb"
    fake_adb.touch()
    monkeypatch.setenv("PATH", str(tmp_path))
    with mock.patch("shutil.which", return_value=str(fake_adb)) as m:
        assert ps.resolve_adb() == str(fake_adb)
        m.assert_called_once_with("adb")


def test_resolve_adb_windows_platform_tools(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_platform(monkeypatch, "win32")
    # Nada en PATH (shutil.which no encuentra nada).
    monkeypatch.setenv("PATH", "")
    with mock.patch("shutil.which", return_value=None):
        # platform-tools en PROGRAMFILES.
        pf = tmp_path / "Program Files"
        pt = pf / "platform-tools"
        pt.mkdir(parents=True)
        (pt / "adb.exe").touch()
        monkeypatch.setenv("PROGRAMFILES", str(pf))
        monkeypatch.delenv("PROGRAMW6432", raising=False)
        monkeypatch.delenv("PROGRAMFILES(X86)", raising=False)
        monkeypatch.delenv("LOCALAPPDATA", raising=False)
        monkeypatch.delenv("USERPROFILE", raising=False)

        result = ps.resolve_adb()
        assert result == str(pt / "adb.exe")


def test_resolve_adb_fallback_name(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "linux")
    monkeypatch.setenv("PATH", "")
    assert ps.resolve_adb() == "adb"


def test_resolve_fastboot_from_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_platform(monkeypatch, "linux")
    fake_fb = tmp_path / "fastboot"
    fake_fb.touch()
    monkeypatch.setenv("PATH", str(tmp_path))
    with mock.patch("shutil.which", return_value=str(fake_fb)) as m:
        assert ps.resolve_fastboot() == str(fake_fb)
        m.assert_called_once_with("fastboot")


def test_resolve_fastboot_windows_platform_tools(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_platform(monkeypatch, "win32")
    monkeypatch.setenv("PATH", "")
    with mock.patch("shutil.which", return_value=None):
        pf = tmp_path / "Program Files"
        pt = pf / "platform-tools"
        pt.mkdir(parents=True)
        (pt / "fastboot.exe").touch()
        monkeypatch.setenv("PROGRAMFILES", str(pf))
        monkeypatch.delenv("PROGRAMW6432", raising=False)
        monkeypatch.delenv("PROGRAMFILES(X86)", raising=False)
        monkeypatch.delenv("LOCALAPPDATA", raising=False)
        monkeypatch.delenv("USERPROFILE", raising=False)

        result = ps.resolve_fastboot()
        assert result == str(pt / "fastboot.exe")


def test_resolve_fastboot_fallback_name(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_platform(monkeypatch, "linux")
    monkeypatch.setenv("PATH", "")
    assert ps.resolve_fastboot() == "fastboot"


def test_adb_names_windows_prefer_exe(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """ADB_NAMES de Windows prueba primero adb.exe, luego adb."""
    _set_platform(monkeypatch, "win32")
    fake_adb = tmp_path / "adb.exe"
    fake_adb.touch()
    monkeypatch.setenv("PATH", str(tmp_path))
    with mock.patch("shutil.which", side_effect=lambda name: str(fake_adb) if name == "adb.exe" else None):
        assert ps.resolve_adb() == str(fake_adb)

    # Si no hay adb.exe pero sí adb, resuelve a adb.
    fake_adb2 = tmp_path / "adb"
    fake_adb2.touch()
    with mock.patch("shutil.which", side_effect=lambda name: str(fake_adb2) if name == "adb" else None):
        assert ps.resolve_adb() == str(fake_adb2)
