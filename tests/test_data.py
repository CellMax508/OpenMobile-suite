"""Pruebas unitarias e integración para el servicio de datos (ETAPA 6)."""

from __future__ import annotations

import hashlib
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


# ------------------------------------------------------------------
# Migración v4 → v5 (columna backup_type)
# ------------------------------------------------------------------

def _make_v4_db(db_path: Path) -> None:
    """Crea una DB en schema_version=4 con app_backups SIN backup_type (estado real pre-fix)."""
    import sqlite3

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS app_backups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            package_name TEXT NOT NULL,
            filename TEXT NOT NULL,
            rel_path TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            device_serial TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )
    conn.execute(
        "INSERT OR REPLACE INTO meta (key, value, updated_at) "
        "VALUES ('schema_version', '4', datetime('now'))"
    )
    conn.commit()
    conn.close()


def test_migrate_v4_to_v5_adds_backup_type(data_env, tmp_path: Path):
    """Una DB en versión 4 sin backup_type se migra a 5 y list_backups() no falla."""
    storage, db, audit, device_service = data_env
    db.close()

    # Crear StorageManager con data_root donde ya existe una DB en versión 4.
    hdd_root = tmp_path / "hdd_v4"
    hdd_root.mkdir(parents=True, exist_ok=True)
    v4_path = hdd_root / "openmobile.db"
    _make_v4_db(v4_path)

    storage_v4 = StorageManager(data_root=hdd_root, cache_dir=tmp_path / "cache_v4")
    db_v4 = SQLiteAdapter(storage_v4)
    conn = db_v4.connect()

    # La migración 005 debió agregar la columna backup_type.
    cols = [row["name"] for row in conn.execute("PRAGMA table_info(app_backups)")]
    assert "backup_type" in cols, f"backup_type no está en columnas: {cols}"

    # list_backups() debe funcionar sin tragar la excepción.
    data_service = DataService(storage_v4, db_v4, audit, device_service)
    backups = data_service.list_backups()
    assert isinstance(backups, tuple)

    # Se puede insertar un backup con backup_type='data' y leerlo.
    now = "2026-01-01T00:00:00+00:00"
    with db_v4.connection:
        db_v4.connection.execute(
            "INSERT INTO app_backups (package_name, filename, rel_path, sha256, size_bytes, device_serial, created_at, backup_type) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("com.example.app", "com.example.app_SERIAL_data.ab", "backups/com.example.app_SERIAL_data.ab", "abc123", 100, "SERIAL", now, "data"),
        )
    db_v4.connection.commit()

    backups = data_service.list_backups()
    assert len(backups) == 1
    assert backups[0].backup_type == "data"
    db_v4.close()


# ------------------------------------------------------------------
# backup_app_data con FakeCommandRunner
# ------------------------------------------------------------------

def test_backup_app_data_creates_ab_file(data_env, tmp_path: Path):
    """backup_app_data guarda un .ab con nombre único y registra backup_type='data'."""
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    backed_up: list[str] = []

    def fake_runner(args, *, timeout):
        if "pm" in args and "list" in args:
            return CommandResult(ok=True, stdout="package:com.example.app\n")
        if "backup" in args:
            backed_up.append(list(args))
            part = Path(args[args.index("-f") + 1])
            part.parent.mkdir(parents=True, exist_ok=True)
            part.write_bytes(b"FAKE_AB_BACKUP")
            return CommandResult(ok=True, stdout="")
        return CommandResult(ok=True, stdout="")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)
    entry = data_service.backup_app_data("SERIAL123", "com.example.app")

    assert entry is not None
    assert entry.package_name == "com.example.app"
    assert entry.backup_type == "data"
    assert entry.filename.endswith(".ab")
    assert any("backup" in c and "-f" in c and "com.example.app" in c for c in backed_up)

    real_path = storage.paths.data_root / entry.rel_path
    assert real_path.exists()
    assert real_path.read_bytes() == b"FAKE_AB_BACKUP"

    backups = data_service.list_backups()
    assert any(b.backup_type == "data" for b in backups)


def test_backup_app_data_unsupported_returns_none(data_env):
    """Si adb backup falla, backup_app_data devuelve None y no registra nada."""
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    def fake_runner(args, *, timeout):
        return CommandResult(ok=False, error="adb: device unauthorized")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)
    entry = data_service.backup_app_data("SERIAL123", "com.example.app")
    assert entry is None
    assert data_service.list_backups() == ()


# ------------------------------------------------------------------
# restore_backup: APK y datos con verificación de argumentos adb
# ------------------------------------------------------------------

def test_restore_backup_apk_invokes_adb_install(data_env, tmp_path: Path):
    """Restaurar un backup tipo apk ejecuta 'adb -s SERIAL install -r <archivo>'."""
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    calls: list[list[str]] = []

    def fake_runner(args, *, timeout):
        calls.append(list(args))
        if "install" in args:
            return CommandResult(ok=True, stdout="Success")
        return CommandResult(ok=True, stdout="")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)

    # Crear archivo real con checksum conocido.
    backup_dir = storage.paths.backup_dir
    backup_dir.mkdir(parents=True, exist_ok=True)
    apk_path = backup_dir / "com.example.app_SERIAL.apk"
    apk_path.write_bytes(b"FAKE_APK")
    checksum = hashlib.sha256(b"FAKE_APK").hexdigest()

    entry = AppBackupEntry(
        id=1,
        package_name="com.example.app",
        filename="com.example.app_SERIAL.apk",
        rel_path=f"backups/{apk_path.name}",
        sha256=checksum,
        size_bytes=apk_path.stat().st_size,
        device_serial="SERIAL",
        created_at="2026-01-01T00:00:00+00:00",
        backup_type="apk",
    )

    ok = data_service.restore_backup(entry, "SERIAL", "RESTAURAR com.example.app")
    assert ok is True
    assert any(
        "install" in c and "-r" in c and str(apk_path) in c and "-s" in c and "SERIAL" in c
        for c in calls
    )


def test_restore_backup_data_ok_invokes_adb_restore(data_env, tmp_path: Path):
    """Restaurar un backup tipo data ejecuta 'adb -s SERIAL restore <archivo>' tras verificar checksum."""
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    calls: list[list[str]] = []

    def fake_runner(args, *, timeout):
        calls.append(list(args))
        if "restore" in args:
            return CommandResult(ok=True, stdout="")
        return CommandResult(ok=True, stdout="")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)

    backup_dir = storage.paths.backup_dir
    backup_dir.mkdir(parents=True, exist_ok=True)
    ab_path = backup_dir / "com.example.app_SERIAL_data.ab"
    ab_path.write_bytes(b"FAKE_AB_DATA")
    checksum = hashlib.sha256(b"FAKE_AB_DATA").hexdigest()

    entry = AppBackupEntry(
        id=2,
        package_name="com.example.app",
        filename="com.example.app_SERIAL_data.ab",
        rel_path=f"backups/{ab_path.name}",
        sha256=checksum,
        size_bytes=ab_path.stat().st_size,
        device_serial="SERIAL",
        created_at="2026-01-01T00:00:00+00:00",
        backup_type="data",
    )

    ok = data_service.restore_backup(entry, "SERIAL", "RESTAURAR com.example.app")
    assert ok is True
    assert any(
        "restore" in c and str(ab_path) in c and "-s" in c and "SERIAL" in c
        for c in calls
    ), f"Llamadas adb: {calls}"


def test_restore_backup_data_adb_failure_returns_false(data_env):
    """Si adb restore falla, restore_backup devuelve False sin simular éxito."""
    storage, db, audit, device_service = data_env
    _make_serial_authorized(device_service)

    def fake_runner(args, *, timeout):
        if "restore" in args:
            return CommandResult(ok=False, error="adb: restore failed")
        return CommandResult(ok=True, stdout="")

    data_service = DataService(storage, db, audit, device_service, runner=fake_runner)

    entry = AppBackupEntry(
        id=3,
        package_name="com.example.app",
        filename="com.example.app_SERIAL_data.ab",
        rel_path="backups/com.example.app_SERIAL_data.ab",
        sha256="0" * 64,
        size_bytes=0,
        device_serial="SERIAL",
        created_at="2026-01-01T00:00:00+00:00",
        backup_type="data",
    )

    ok = data_service.restore_backup(entry, "SERIAL", "RESTAURAR com.example.app")
    assert ok is False
