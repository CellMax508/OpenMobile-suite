"""Adaptador SQLite con WAL, claves foráneas y migración inicial."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from openmobile.core.storage import StorageManager

SCHEMA_VERSION = 1
MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "scripts"


class SQLiteAdapter:
    """Envoltura sobre sqlite3 con PRAGMAs de la política de almacenamiento.

    Nunca almacena BLOBs. Aplica la migración inicial al abrir si el esquema
    está desactualizado.
    """

    def __init__(self, storage: StorageManager) -> None:
        self._storage = storage
        self._conn: sqlite3.Connection | None = None

    def connect(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn

        db_path = self._storage.paths.db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(str(db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")

        self._conn = conn
        self._migrate()
        return conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    @property
    def connection(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("SQLiteAdapter no está conectado. Llame a connect() primero.")
        return self._conn

    # ------------------------------------------------------------------
    # Migración
    # ------------------------------------------------------------------

    def _current_schema_version(self) -> int:
        row = self.connection.execute(
            "SELECT value FROM meta WHERE key = 'schema_version'"
        ).fetchone()
        return int(row["value"]) if row else 0

    def _migrate(self) -> None:
        version = self._current_schema_version()
        if version >= SCHEMA_VERSION:
            return

        matches = sorted(MIGRATIONS_DIR.glob(f"migrate_{version + 1:03d}_*.sql"))
        for file in matches:
            sql = file.read_text(encoding="utf-8")
            self.connection.executescript(sql)
            self.connection.commit()

        self.connection.execute(
            "INSERT OR REPLACE INTO meta (key, value, updated_at) "
            "VALUES ('schema_version', ?, datetime('now'))",
            (str(SCHEMA_VERSION),),
        )
        self.connection.commit()
