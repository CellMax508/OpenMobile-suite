"""Adaptador SQLite con WAL, claves foráneas y migración inicial."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from openmobile.core.audit import AuditEntry
from openmobile.core.storage import StorageManager

SCHEMA_VERSION = 5
MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "scripts"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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
        try:
            row = self.connection.execute(
                "SELECT value FROM meta WHERE key = 'schema_version'"
            ).fetchone()
        except sqlite3.OperationalError:
            # Base nueva: todavía no existe la tabla meta.
            return 0
        return int(row["value"]) if row else 0

    def _migrate(self) -> None:
        version = self._current_schema_version()
        if version >= SCHEMA_VERSION:
            return

        for target in range(version + 1, SCHEMA_VERSION + 1):
            matches = sorted(MIGRATIONS_DIR.glob(f"migrate_{target:03d}_*.sql"))
            if not matches:
                raise RuntimeError(
                    f"Falta la migración {target:03d} en {MIGRATIONS_DIR}"
                )
            for file in matches:
                sql = file.read_text(encoding="utf-8")
                self.connection.executescript(sql)
            self.connection.execute(
                "INSERT OR REPLACE INTO meta (key, value, updated_at) "
                "VALUES ('schema_version', ?, ?)",
                (str(target), _utc_now()),
            )
            self.connection.commit()

    # ------------------------------------------------------------------
    # Configuración
    # ------------------------------------------------------------------

    def get_config(self, key: str, default: str | None = None) -> str | None:
        """Lee un valor de la tabla ``config``."""
        row = self.connection.execute(
            "SELECT value FROM config WHERE key = ?", (key,)
        ).fetchone()
        return str(row["value"]) if row is not None else default

    def set_config(self, key: str, value: str) -> None:
        """Guarda un valor en la tabla ``config``."""
        now = _utc_now()
        with self.connection:
            self.connection.execute(
                "INSERT INTO config (key, value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET "
                "value = excluded.value, updated_at = excluded.updated_at",
                (key, value, now),
            )

    # ------------------------------------------------------------------
    # Auditoría y estado de storage
    # ------------------------------------------------------------------

    def record_audit(
        self,
        *,
        action: str,
        result: str,
        target: str | None = None,
        details: str | None = None,
        actor: str = "system",
    ) -> None:
        """Inserta una entrada en ``audit_log``."""
        now = _utc_now()
        with self.connection:
            self.connection.execute(
                "INSERT INTO audit_log (timestamp, actor, action, target, result, details) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (now, actor, action, target, result, details),
            )

    def recent_audit(self, limit: int = 10) -> tuple[AuditEntry, ...]:
        """Devuelve las últimas entradas de auditoría, más recientes primero."""
        rows = self.connection.execute(
            "SELECT id, timestamp, actor, action, target, result, details "
            "FROM audit_log ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return tuple(
            AuditEntry(
                id=int(row["id"]),
                timestamp=str(row["timestamp"]),
                actor=str(row["actor"]),
                action=str(row["action"]),
                target=str(row["target"]) if row["target"] is not None else None,
                result=str(row["result"]),
                details=str(row["details"]) if row["details"] is not None else None,
            )
            for row in rows
        )

    def save_storage_state(self, data_root: str, writable: bool, limited_mode: bool) -> None:
        """Guarda el resultado de la verificación de storage del arranque."""
        now = _utc_now()
        with self.connection:
            self.connection.execute(
                "INSERT INTO storage_state (id, data_root, writable, limited_mode, checked_at) "
                "VALUES (1, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET "
                "data_root = excluded.data_root, writable = excluded.writable, "
                "limited_mode = excluded.limited_mode, checked_at = excluded.checked_at",
                (data_root, int(writable), int(limited_mode), now),
            )
