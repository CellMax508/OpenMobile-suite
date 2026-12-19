"""Configuración de pytest para OpenMobile Suite."""

from __future__ import annotations

from pathlib import Path

import pytest

from openmobile.core.storage import StorageManager


@pytest.fixture
def tmp_storage(tmp_path: Path) -> StorageManager:
    """StorageManager con rutas temporales (NVMe simulado en tmp_path)."""
    data_root = tmp_path / "data_root"
    cache_dir = tmp_path / "cache"
    return StorageManager(data_root=data_root, cache_dir=cache_dir)


@pytest.fixture
def limited_storage(tmp_path: Path) -> StorageManager:
    """StorageManager con data_root inexistente (simula HDD no montado -> modo limitado)."""
    data_root = tmp_path / "no_such_mount" / "openmobile-suite"
    cache_dir = tmp_path / "cache"
    return StorageManager(data_root=data_root, cache_dir=cache_dir)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Evita llamadas accidentales a la red en tests unitarios."""
    monkeypatch.delenv("OPENMOBILE_DATA_ROOT", raising=False)
    monkeypatch.delenv("OPENMOBILE_CACHE_DIR", raising=False)
