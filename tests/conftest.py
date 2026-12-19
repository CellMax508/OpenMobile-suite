"""Configuración de pytest para OpenMobile Suite."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
from openmobile.services.audit_service import AuditService
from openmobile.services.home_service import HomeService

# Los tests de UI corren sin servidor gráfico (CI / terminal).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def tmp_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> StorageManager:
    """StorageManager con rutas temporales (NVMe y HDD simulados en tmp_path)."""
    monkeypatch.setenv("OPENMOBILE_LOCAL_SHARE", str(tmp_path / "local_share"))
    data_root = tmp_path / "data_root"
    cache_dir = tmp_path / "cache"
    return StorageManager(data_root=data_root, cache_dir=cache_dir)


@pytest.fixture
def limited_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> StorageManager:
    """StorageManager con data_root inexistente (simula HDD no montado -> modo limitado)."""
    monkeypatch.setenv("OPENMOBILE_LOCAL_SHARE", str(tmp_path / "local_share"))
    data_root = tmp_path / "no_such_mount" / "openmobile-suite"
    cache_dir = tmp_path / "cache"
    return StorageManager(data_root=data_root, cache_dir=cache_dir)


@pytest.fixture
def db(tmp_storage: StorageManager) -> Iterator[SQLiteAdapter]:
    """Base SQLite temporal con el esquema inicial aplicado."""
    tmp_storage.paths.data_root.mkdir(parents=True, exist_ok=True)
    tmp_storage.check_storage()
    tmp_storage.ensure_data_root()
    adapter = SQLiteAdapter(tmp_storage)
    adapter.connect()
    yield adapter
    adapter.close()


@pytest.fixture
def home_service(tmp_storage: StorageManager, db: SQLiteAdapter) -> HomeService:
    """HomeService real con plugins descubiertos y auditoría vacía."""
    manager = PluginManager()
    manager.discover()
    return HomeService(AuditService(db), manager, tmp_storage)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Evita llamadas accidentales a la red en tests unitarios."""
    monkeypatch.delenv("OPENMOBILE_DATA_ROOT", raising=False)
    monkeypatch.delenv("OPENMOBILE_CACHE_DIR", raising=False)
