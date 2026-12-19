"""Servicio de auditoría: registra y consulta operaciones en SQLite."""

from __future__ import annotations

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.audit import AuditEntry


class AuditService:
    """Interfaz de la capa de servicios sobre ``audit_log``."""

    def __init__(self, db: SQLiteAdapter) -> None:
        self._db = db

    @property
    def db(self) -> SQLiteAdapter:
        """Adaptador de base de datos subyacente (acceso público, sin atributos privados)."""
        return self._db

    def log(
        self,
        action: str,
        result: str,
        *,
        target: str | None = None,
        details: str | None = None,
        actor: str = "system",
    ) -> None:
        """Registra una operación en la auditoría."""
        self._db.record_audit(
            action=action,
            result=result,
            target=target,
            details=details,
            actor=actor,
        )

    def recent(self, limit: int = 10) -> tuple[AuditEntry, ...]:
        """Devuelve las últimas ``limit`` operaciones, más recientes primero."""
        return self._db.recent_audit(limit)
