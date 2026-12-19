import hashlib
from pathlib import Path

import pytest

from openmobile.core.firmware.catalog import FirmwareCatalog
from openmobile.core.storage import StorageManager


@pytest.fixture
def mock_storage(tmp_path: Path) -> StorageManager:
    # Crear estructura temporal
    data_root = tmp_path / "datos"
    cache_dir = tmp_path / "cache"
    data_root.mkdir()
    cache_dir.mkdir()

    storage = StorageManager(data_root=data_root, cache_dir=cache_dir)
    storage.ensure_data_root()
    return storage

def test_firmware_verification(mock_storage: StorageManager) -> None:
    catalog = FirmwareCatalog(mock_storage)
    firmware_file = mock_storage.paths.firmware_dir / "test.img"
    content = b"fake-firmware-data"
    firmware_file.write_bytes(content)

    # Calcular SHA256 real
    expected_hash = hashlib.sha256(content).hexdigest()

    assert catalog.verify_checksum(firmware_file, expected_hash) is True
    assert catalog.verify_checksum(firmware_file, "wrong-hash") is False

@pytest.mark.integration
def test_firmware_staging_needs_hardware() -> None:
    # Este test saltará si no hay dispositivo/almacenamiento real
    pass
