"""Modelo de una entrada del registro de auditoría."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AuditEntry:
    """Una operación registrada en ``audit_log``."""

    id: int
    timestamp: str
    actor: str
    action: str
    target: str | None
    result: str
    details: str | None
