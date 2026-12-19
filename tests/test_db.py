"""Pruebas del adaptador SQLite y del registro de auditoría (ETAPAS 1-2)."""

from __future__ import annotations

from openmobile.adapters.sqlite_adapter import SCHEMA_VERSION, SQLiteAdapter
from openmobile.core.storage import StorageManager


def _prepare_storage(storage: StorageManager) -> None:
    storage.paths.data_root.mkdir(parents=True, exist_ok=True)
    storage.check_storage()
    storage.ensure_data_root()


def test_fresh_database_migrates_and_records_audit(tmp_storage: StorageManager) -> None:
    _prepare_storage(tmp_storage)
    adapter = SQLiteAdapter(tmp_storage)
    try:
        adapter.connect()

        row = adapter.connection.execute(
            "SELECT value FROM meta WHERE key = 'schema_version'"
        ).fetchone()
        assert row is not None
        assert int(row["value"]) == SCHEMA_VERSION

        adapter.record_audit(action="test_action", result="ok", target="device-1")
        adapter.record_audit(action="second_action", result="ok")
        entries = adapter.recent_audit(10)

        assert [entry.action for entry in entries] == ["second_action", "test_action"]
        assert entries[1].target == "device-1"

        adapter.save_storage_state(str(tmp_storage.paths.data_root), True, False)
        state = adapter.connection.execute(
            "SELECT * FROM storage_state WHERE id = 1"
        ).fetchone()
        assert state is not None
        assert state["limited_mode"] == 0
        assert state["writable"] == 1
    finally:
        adapter.close()
