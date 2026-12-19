"""Pruebas unitarias e integración para el servicio de datos (ETAPA 6)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from openmobile.adapters.commands import CommandResult
from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.storage import StorageManager
from openmobile.services.audit_service import AuditService
from openmobile.services.config_service import ConfigService
from openmobile.services.data_service import AppBackupEntry, DataService
from openmobile.services.device_service import DeviceService
from openmobile.ui.data_admin_view import DataAdminView


@pytest.fixture
def data_env(tmp_path: Path):
    """Entorno aislado por test: DB en tmp_path (no toca la DB real)."""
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


def _make_serial_authorized(device_service: DeviceService) -> None:
    device_service.set_serial_authorized(True)


def test_data_service_limited_mode(data_env):
    storage, db, audit, device_service = data_env
    storage.limited_mode = True
    data_service = DataService(storage, db, audit, device_service)

    packages = data_service.list_packages("123456")
    assert packages == ()
    assert data_service.list_backups() == ()


def test_data_service_fake_runner(data_env, tmp_path: Path):
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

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
            return CommandResult(
                ok=True,
                stdout=(
                    "drwxr-xr-x 2 root root 4096 2026-12-19 12:00 Download\n"
                    "-rw-r--r-- 1 root root 123 2026-12-19 12:00 file.txt\n"
                ),
            )
        return CommandResult(ok=True, stdout="")

    data_service_exp = DataService(storage, db, audit, device_service, runner=fake_runner_ls)
    files = data_service_exp.explore_list("SERIAL123", "/sdcard")
    assert len(files) == 2
    assert files[0].name == "Download"
    assert files[0].is_dir is True
    assert files[1].name == "file.txt"
    assert files[1].is_dir is False


def test_backup_unique_filename_no_overwrite(data_env, tmp_path: Path):
    """Dos backups seguidos del mismo paquete generan archivos y filas distintas."""
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    created_paths: list[Path] = []

    def fake_runner(args, *, timeout):
        if "pm" in args and "list" in args:
            return CommandResult(ok=True, stdout="package:com.example.app\n")
        if "pm" in args and "path" in args:
            return CommandResult(ok=True, stdout="package:/data/app/com.example.app-1/base.apk\n")
        if "pull" in args:
            apk_path = Path(args[-1])
            apk_path.parent.mkdir(parents=True, exist_ok=True)
            apk_path.write_bytes(b"FAKE_APK_CONTENT_BYTES")
            created_paths.append(apk_path)
            return CommandResult(ok=True, stdout="")
        return CommandResult(ok=True, stdout="")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)

    entry1 = data_service.backup_app("SERIAL123", "com.example.app")
    entry2 = data_service.backup_app("SERIAL123", "com.example.app")

    assert entry1 is not None and entry2 is not None
    assert entry1.filename != entry2.filename
    assert entry1.rel_path != entry2.rel_path
    assert len(created_paths) == 2
    assert created_paths[0] != created_paths[1]

    backups = data_service.list_backups()
    assert len(backups) == 2
    # Ambas filas apuntan a archivos existentes en HDD
    for b in backups:
        real_path = storage.paths.data_root / b.rel_path
        assert real_path.exists()


def test_restore_first_backup_ok(data_env, tmp_path: Path):
    """Restauración del primer backup de dos: checksum OK, confirmación tipada."""
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    installed: list[str] = []

    def fake_runner(args, *, timeout):
        if "pm" in args and "list" in args:
            return CommandResult(ok=True, stdout="package:com.example.app\n")
        if "pm" in args and "path" in args:
            return CommandResult(ok=True, stdout="package:/data/app/com.example.app-1/base.apk\n")
        if "pull" in args:
            apk_path = Path(args[-1])
            apk_path.parent.mkdir(parents=True, exist_ok=True)
            apk_path.write_bytes(b"FAKE_APK_CONTENT_BYTES")
            return CommandResult(ok=True, stdout="")
        if "install" in args:
            installed.append(str(args[-1]))
            return CommandResult(ok=True, stdout="Success")
        return CommandResult(ok=True, stdout="")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)

    entry1 = data_service.backup_app("SERIAL123", "com.example.app")
    entry2 = data_service.backup_app("SERIAL123", "com.example.app")
    assert entry1 is not None and entry2 is not None

    # Restaurar el primero (entry1) con confirmación correcta
    ok = data_service.restore_backup(entry1, "SERIAL123", f"RESTAURAR {entry1.package_name}")
    assert ok is True
    assert installed and installed[-1] == str(storage.paths.data_root / entry1.rel_path)


def test_restore_confirmation_incorrect(data_env):
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    def fake_runner(args, *, timeout):
        return CommandResult(ok=True, stdout="package:com.example.app\n")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)
    entry = AppBackupEntry(
        id=1,
        package_name="com.example.app",
        filename="com.example.app_SERIAL.apk",
        rel_path="backups/com.example.app_SERIAL.apk",
        sha256="deadbeef",
        size_bytes=10,
        device_serial="SERIAL",
        created_at="2026-01-01T00:00:00+00:00",
    )

    # Confirmación incorrecta -> falla sin tocar nada
    ok = data_service.restore_backup(entry, "SERIAL", "RESTAURAR OTRO")
    assert ok is False

    # Confirmación vacía -> falla
    ok = data_service.restore_backup(entry, "SERIAL", "")
    assert ok is False


def test_restore_checksum_invalid(data_env):
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    def fake_runner(args, *, timeout):
        return CommandResult(ok=True, stdout="package:com.example.app\n")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)
    entry = AppBackupEntry(
        id=1,
        package_name="com.example.app",
        filename="com.example.app_SERIAL.apk",
        rel_path="backups/com.example.app_SERIAL.apk",
        sha256="checksum_invalido",
        size_bytes=10,
        device_serial="SERIAL",
        created_at="2026-01-01T00:00:00+00:00",
    )

    ok = data_service.restore_backup(entry, "SERIAL", "RESTAURAR com.example.app")
    assert ok is False


def test_install_and_uninstall_apk(data_env):
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    calls: list[list[str]] = []

    def fake_runner(args, *, timeout):
        calls.append(list(args))
        if "install" in args:
            return CommandResult(ok=True, stdout="Success")
        if "uninstall" in args:
            return CommandResult(ok=True, stdout="Success")
        return CommandResult(ok=True, stdout="")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)

    apk_path = Path("/tmp/fake.apk")
    ok, err = data_service.install_apk("SERIAL123", apk_path)
    assert ok is True
    assert "Success" in err

    ok, err = data_service.uninstall_app("SERIAL123", "com.example.app")
    assert ok is True
    assert "Success" in err

    # Verificar que se invocó adb con argumentos en lista (sin shell)
    assert any("install" in c and "-r" in c for c in calls)
    assert any("uninstall" in c and "com.example.app" in c for c in calls)


def test_explore_list_names_with_spaces(data_env):
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    def fake_runner(args, *, timeout):
        if "ls" in args:
            return CommandResult(
                ok=True,
                stdout=(
                    "drwxr-xr-x 2 root root 4096 2026-12-19 12:00 Mi Carpeta\n"
                    "-rw-r--r-- 1 root root 123 2026-12-19 12:00 archivo con espacios.txt\n"
                ),
            )
        return CommandResult(ok=True, stdout="")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)
    files = data_service.explore_list("SERIAL123", "/sdcard")

    assert len(files) == 2
    assert files[0].name == "Mi Carpeta"
    assert files[0].is_dir is True
    assert files[1].name == "archivo con espacios.txt"
    assert files[1].is_dir is False


def test_explore_list_selinux_extra_columns(data_env):
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    def fake_runner(args, *, timeout):
        if "ls" in args:
            return CommandResult(
                ok=True,
                stdout=(
                    "-rw-r--r-- 1 root root u:object_r:system_file:s0 123 2026-12-19 12:00 file.txt\n"
                ),
            )
        return CommandResult(ok=True, stdout="")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)
    files = data_service.explore_list("SERIAL123", "/sdcard")

    assert len(files) == 1
    assert files[0].name == "file.txt"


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


# ------------------------------------------------------------------
# Pruebas de DataAdminView en modo limitado (sin device real)
# ------------------------------------------------------------------

def _make_view_limited(tmp_path: Path, qtbot):
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    storage = StorageManager(data_root=tmp_path / "hdd_nonexistent", cache_dir=tmp_path / "cache")
    storage.check_storage()
    storage.ensure_data_root()

    db = SQLiteAdapter(storage)
    db.connect()
    audit = AuditService(db)
    config = ConfigService(db)
    device_service = DeviceService(db, audit, config)

    data_service = DataService(storage, db, audit, device_service)
    view = DataAdminView(data_service, storage, device_service)
    view.show()
    return view, storage, db, device_service


def test_data_admin_view_limited_mode(qtbot, tmp_path: Path):
    """En modo limitado: LimitedWarning visible y acciones deshabilitadas."""
    import os

    old = os.environ.get("OPENMOBILE_LOCAL_SHARE")
    os.environ["OPENMOBILE_LOCAL_SHARE"] = str(tmp_path / "local_share")

    try:
        storage = StorageManager(data_root=tmp_path / "hdd_nonexistent", cache_dir=tmp_path / "cache")
        storage.check_storage()
        storage.ensure_data_root()

        db = SQLiteAdapter(storage)
        db.connect()
        audit = AuditService(db)
        config = ConfigService(db)
        device_service = DeviceService(db, audit, config)
        data_service = DataService(storage, db, audit, device_service)

        view = DataAdminView(data_service, storage, device_service)

        warning = view.findChild(object, "LimitedWarning")
        assert warning is not None, "No se encontró el QLabel LimitedWarning"

        for btn in (
            view.backup_btn,
            view.restore_btn,
            view.install_apk_btn,
            view.uninstall_btn,
            view.explore_btn,
            view.pull_btn,
            view.push_btn,
        ):
            assert not btn.isEnabled(), f"{btn.objectName() or btn.text()} debería estar deshabilitado en modo limitado"

        db.close()
    finally:
        if old is None:
            os.environ.pop("OPENMOBILE_LOCAL_SHARE", None)
        else:
            os.environ["OPENMOBILE_LOCAL_SHARE"] = old
