"""Repositorio SQLite del historial de conexiones de dispositivos."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.device import DetectedDevice, DeviceHistoryEntry


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DeviceRepository:
    """Persistencia de sesiones de conexión en la tabla ``devices``."""

    def __init__(self, db: SQLiteAdapter) -> None:
        self._db = db

    def insert_connection(
        self, device: DetectedDevice, *, connected_at: str | None = None
    ) -> int:
        """Inserta una conexión nueva y devuelve su id."""
        now = connected_at or _utc_now()
        with self._db.connection:
            cursor = self._db.connection.execute(
                "INSERT INTO devices ("
                "connected_at, disconnected_at, transport, state, serial, "
                "vendor_id, product_id, manufacturer, model, product, device, "
                "android_version, sdk, created_at, updated_at"
                ") VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    now,
                    device.transport,
                    device.state,
                    device.serial,
                    device.vendor_id,
                    device.product_id,
                    device.manufacturer,
                    device.model,
                    device.product,
                    device.device,
                    device.android_version,
                    device.sdk,
                    now,
                    now,
                ),
            )
        row_id = cursor.lastrowid
        if row_id is None:
            raise RuntimeError("SQLite no devolvió el id de la conexión insertada")
        return int(row_id)

    def update_connection(
        self, row_id: int, device: DetectedDevice, *, updated_at: str | None = None
    ) -> None:
        """Actualiza estado e identidad de una conexión activa."""
        now = updated_at or _utc_now()
        with self._db.connection:
            self._db.connection.execute(
                "UPDATE devices SET state = ?, serial = ?, vendor_id = ?, "
                "product_id = ?, manufacturer = ?, model = ?, product = ?, "
                "device = ?, android_version = ?, sdk = ?, updated_at = ? "
                "WHERE id = ?",
                (
                    device.state,
                    device.serial,
                    device.vendor_id,
                    device.product_id,
                    device.manufacturer,
                    device.model,
                    device.product,
                    device.device,
                    device.android_version,
                    device.sdk,
                    now,
                    row_id,
                ),
            )

    def close_connection(self, row_id: int, *, disconnected_at: str | None = None) -> None:
        """Marca una conexión como desconectada."""
        now = disconnected_at or _utc_now()
        with self._db.connection:
            self._db.connection.execute(
                "UPDATE devices SET disconnected_at = ?, updated_at = ? "
                "WHERE id = ? AND disconnected_at IS NULL",
                (now, now, row_id),
            )

    def close_open_connections(self, *, disconnected_at: str | None = None) -> int:
        """Cierra sesiones abiertas de una ejecución anterior (p. ej. tras un cierre brusco)."""
        now = disconnected_at or _utc_now()
        with self._db.connection:
            cursor = self._db.connection.execute(
                "UPDATE devices SET disconnected_at = ?, updated_at = ? "
                "WHERE disconnected_at IS NULL",
                (now, now),
            )
        return int(cursor.rowcount)

    def clear_serials(self, *, updated_at: str | None = None) -> None:
        """Borra los seriales almacenados (al revocar la autorización)."""
        now = updated_at or _utc_now()
        with self._db.connection:
            self._db.connection.execute(
                "UPDATE devices SET serial = NULL, updated_at = ? "
                "WHERE serial IS NOT NULL",
                (now,),
            )

    def recent_connections(self, limit: int = 20) -> tuple[DeviceHistoryEntry, ...]:
        """Devuelve las últimas conexiones, más recientes primero."""
        rows = self._db.connection.execute(
            "SELECT id, connected_at, disconnected_at, transport, state, serial, "
            "vendor_id, product_id, manufacturer, model, product, device, "
            "android_version, sdk FROM devices ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return tuple(self._entry_from_row(row) for row in rows)

    @staticmethod
    def _entry_from_row(row: sqlite3.Row) -> DeviceHistoryEntry:
        def optional(name: str) -> str | None:
            value = row[name]
            return str(value) if value is not None else None

        return DeviceHistoryEntry(
            id=int(row["id"]),
            connected_at=str(row["connected_at"]),
            disconnected_at=optional("disconnected_at"),
            transport=str(row["transport"]),
            state=str(row["state"]),
            serial=optional("serial"),
            vendor_id=optional("vendor_id"),
            product_id=optional("product_id"),
            manufacturer=optional("manufacturer"),
            model=optional("model"),
            product=optional("product"),
            device=optional("device"),
            android_version=optional("android_version"),
            sdk=optional("sdk"),
        )
