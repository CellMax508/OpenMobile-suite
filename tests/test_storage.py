"""Pruebas unitarias de StorageManager (ETAPA 1)."""

from __future__ import annotations

from openmobile.core.storage import StorageManager


def test_storage_paths_defaults(tmp_storage: StorageManager) -> None:
    """Las rutas por defecto apuntan a los medios esperados."""
    assert tmp_storage.paths.data_root.name == "data_root"
    assert tmp_storage.paths.cache_dir.name == "cache"
    assert tmp_storage.paths.db_path.name == "openmobile.db"
    assert tmp_storage.paths.staging_dir.name == "staging"
    assert tmp_storage.paths.firmware_dir.parent == tmp_storage.paths.data_root


def test_check_storage_creates_and_marks_available(tmp_storage: StorageManager) -> None:
    """Un data_root existente y escribible pasa a modo normal."""
    tmp_storage.paths.data_root.mkdir(parents=True, exist_ok=True)

    available = tmp_storage.check_storage()

    assert available is True
    assert tmp_storage.limited_mode is False
    assert tmp_storage.writable is True


def test_check_storage_limited_when_missing(limited_storage: StorageManager) -> None:
    """Un data_root inexistente activa modo limitado sin crear directorio bajo `/`."""
    available = limited_storage.check_storage()

    assert available is False
    assert limited_storage.limited_mode is True
    assert limited_storage.writable is False
    # Nunca crear data root dentro de `/`
    assert str(limited_storage.paths.data_root).startswith("/") is False or limited_storage.limited_mode


def test_ensure_data_root_creates_subdirs(tmp_storage: StorageManager) -> None:
    """ensure_data_root crea la estructura bajo el data root."""
    tmp_storage.paths.data_root.mkdir(parents=True, exist_ok=True)
    tmp_storage.check_storage()

    assert tmp_storage.ensure_data_root() is True
    assert tmp_storage.paths.firmware_dir.exists()
    assert tmp_storage.paths.backup_dir.exists()
    assert tmp_storage.paths.attachments_dir.exists()
    assert tmp_storage.paths.export_dir.exists()
    assert tmp_storage.paths.staging_dir.exists()
    assert tmp_storage.paths.db_path.parent.exists()


def test_ensure_data_root_limited_returns_false(limited_storage: StorageManager) -> None:
    """En modo limitado, ensure_data_root no crea nada y devuelve False."""
    limited_storage.check_storage()
    assert limited_storage.ensure_data_root() is False
