import hashlib
from pathlib import Path

import pytest

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.firmware.catalog import FirmwareCatalog
from openmobile.core.storage import StorageManager


def test_firmware_verification_and_import(tmp_storage: StorageManager, db: SQLiteAdapter) -> None:
    catalog = FirmwareCatalog(tmp_storage, db)

    # Crear un archivo de firmware de prueba fuera del data_root
    source_firmware = Path(tmp_storage.paths.cache_dir) / "test_source.img"
    content = b"fake-firmware-data"
    source_firmware.write_bytes(content)
    expected_hash = hashlib.sha256(content).hexdigest()

    # Importar
    entry = catalog.import_firmware(
        source_firmware, expected_hash, model="moto-g52", version="v1"
    )

    assert entry is not None
    assert entry.filename == "test_source.img"
    assert entry.model == "moto-g52"
    assert (tmp_storage.paths.firmware_dir / "test_source.img").exists()

    # Listar
    all_firmware = catalog.list_all()
    assert len(all_firmware) == 1
    assert all_firmware[0].sha256 == expected_hash

def test_firmware_staging(tmp_storage: StorageManager, db: SQLiteAdapter) -> None:
    catalog = FirmwareCatalog(tmp_storage, db)

    # Preparar firmware en HDD
    source = Path(tmp_storage.paths.cache_dir) / "stage_me.img"
    content = b"stage-content"
    source.write_bytes(content)
    sha256 = hashlib.sha256(content).hexdigest()

    entry = catalog.import_firmware(source, sha256)
    assert entry is not None

    # Staging
    staged_path = catalog.stage_firmware(entry)
    assert staged_path is not None
    assert staged_path.exists()
    assert staged_path.parent == tmp_storage.paths.staging_dir
    assert staged_path.read_bytes() == content

    # Limpiar
    catalog.clean_staging()
    assert not staged_path.exists()

@pytest.mark.integration
def test_firmware_integration_skip_if_no_fastboot():
    # Solo corre si hay fastboot y dispositivo real (no simulado en conftest)
    import shutil
    if not shutil.which("fastboot"):
        pytest.skip("fastboot no instalado")

    from openmobile.adapters.commands import run_command
    res = run_command(["fastboot", "devices"], timeout=2.0)
    if not res.ok or not res.stdout.strip():
        pytest.skip("No hay dispositivos fastboot conectados")

    # Aquí iría un test real si se desea, pero el requisito pide skip real
    pass
