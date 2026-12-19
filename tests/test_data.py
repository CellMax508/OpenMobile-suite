"""Pruebas unitarias e integración para el servicio de datos (ETAPA 6)."""

from __future__ import annotations

from pathlib import Path

import pytest

from openmobile.adapters.commands import CommandResult
from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.storage import StorageManager
from openmobile.services.audit_service import AuditService
from openmobile.services.config_service import ConfigService
from openmobile.services.data_service import DataService
from openmobile.services.device_service import DeviceService


@pytest.fixture
def data_env(tmp_path: Path):
    # Aislar la DB de este test para evitar fugas entre tests (db_path es fijo).
    import os

    old = os.environ.get("OPENMOBILE_LOCAL_SHARE")
    os.environ["OPENMOBILE_LOCAL_SHARE"] = str(tmp_path / "local_share")

    data_root = tmp_path / "hdd"
    cache_dir = tmp_path / "cache"
    data_root.mkdir(parents=True, exist_ok=True)
    storage = StorageManager(data_root=data_root, cache_dir=cache_dir)
    storage.check_storage()
    storage.ensure_data_root()

    db = SQLiteAdapter(storage)
    db.connect()
    audit = AuditService(db)
    config = ConfigService(db)
    device_service = DeviceService(db, audit, config)
    try:
        yield storage, db, audit, device_service
    finally:
        db.close()
        if old is None:
            os.environ.pop("OPENMOBILE_LOCAL_SHARE", None)
        else:
            os.environ["OPENMOBILE_LOCAL_SHARE"] = old


def test_data_service_limited_mode(data_env):
    storage, db, audit, device_service = data_env
    storage.limited_mode = True
    data_service = DataService(storage, db, audit, device_service)

    packages = data_service.list_packages("123456")
    assert packages == ()
    assert data_service.list_backups() == ()


def test_data_service_fake_runner(data_env, tmp_path: Path):
    storage, db, audit, device_service = data_env
    device_service.set_serial_authorized(True)

    def fake_runner(args, *, timeout):
        if "pm" in args and "list" in args:
            return CommandResult(ok=True, stdout="package:com.example.app\npackage:com.test.app\n")
        if "pm" in args and "path" in args:
            return CommandResult(ok=True, stdout="package:/data/app/com.example.app-1/base.apk\n")
        if "pull" in args:
            # Crear apk simulado
            apk_path = Path(args[-1])
            apk_path.parent.mkdir(parents=True, exist_ok=True)
            apk_path.write_bytes(b"FAKE_APK_CONTENT_BYTES")
            return CommandResult(ok=True, stdout="")
        return CommandResult(ok=True, stdout="")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)

    packages = data_service.list_packages("SERIAL123")
    assert "com.example.app" in packages

    entry = data_service.backup_app("SERIAL123", "com.example.app")
    assert entry is not None
    assert entry.package_name == "com.example.app"
    assert entry.size_bytes > 0

    backups = data_service.list_backups()
    assert len(backups) == 1
    assert backups[0].package_name == "com.example.app"

    # Explorador
    def fake_runner_ls(args, *, timeout):
        if "ls" in args:
            return CommandResult(ok=True, stdout="drwxr-xr-x 2 root root 4096 2026-12-19 12:00 Download\n-rw-r--r-- 1 root root  123 2026-12-19 12:00 file.txt\n")
        return CommandResult(ok=True, stdout="")

    data_service_exp = DataService(storage, db, audit, device_service, runner=fake_runner_ls)
    files = data_service_exp.explore_list("SERIAL123", "/sdcard")
    assert len(files) == 2
    assert files[0].name == "Download"
    assert files[0].is_dir is True
    assert files[1].name == "file.txt"
    assert files[1].is_dir is False


@pytest.mark.integration
def test_integration_adb_data(data_env):
    storage, db, audit, device_service = data_env
    data_service = DataService(storage, db, audit, device_service)
    # Si no hay dispositivo real o serial autorizado, el test hace skip
    devices = device_service._adb.list_devices().devices
    if not devices:
        pytest.skip("No hay dispositivo ADB conectado para prueba de integración")

    real_serial = devices[0].serial
    device_service.set_serial_authorized(True)
    pkgs = data_service.list_packages(real_serial)
    assert isinstance(pkgs, tuple)
