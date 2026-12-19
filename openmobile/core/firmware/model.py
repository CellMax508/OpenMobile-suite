"""Modelos de dominio para firmware."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FirmwareEntry:
    """Entrada del catálogo de firmware."""

    id: int | None
    filename: str
    rel_path: str
    sha256: str
    size_bytes: int
    model: str | None
    version: str | None
    created_at: str
    last_verified_at: str | None

    @property
    def label(self) -> str:
        """Etiqueta legible."""
        parts = [self.filename]
        if self.model:
            parts.append(self.model)
        if self.version:
            parts.append(self.version)
        return " · ".join(parts)
