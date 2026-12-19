"""Servicios para gestión de catálogo de firmware."""
from __future__ import annotations

import hashlib
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.firmware.model import FirmwareEntry
from openmobile.core.storage import StorageManager


class FirmwareCatalog:
    """Catálogo de firmware basado en almacenamiento híbrido y SQLite."""

    def __init__(self, storage: StorageManager, db: SQLiteAdapter) -> None:
        self.storage = storage
        self.db = db

    def list_all(self) -> list[FirmwareEntry]:
        """Lista todo el firmware registrado en el catálogo."""
        rows = self.db.connection.execute(
            "SELECT * FROM firmware_catalog ORDER BY created_at DESC"
        ).fetchall()
        return [
            FirmwareEntry(
                id=row["id"],
                filename=row["filename"],
                rel_path=row["rel_path"],
                sha256=row["sha256"],
                size_bytes=row["size_bytes"],
                model=row["model"],
                version=row["version"],
                created_at=row["created_at"],
                last_verified_at=row["last_verified_at"],
            )
            for row in rows
        ]

    def verify_checksum(self, file_path: Path, expected_sha256: str) -> bool:
        """Verifica SHA-256 de un archivo."""
        if not file_path.exists():
            return False
        sha256_hash = hashlib.sha256()
        try:
            with open(file_path, "rb") as f:
                for byte_block in iter(lambda: f.read(65536), b""):
                    sha256_hash.update(byte_block)
            return sha256_hash.hexdigest() == expected_sha256
        except OSError:
            return False

    def import_firmware(
        self,
        source_path: Path,
        expected_sha256: str,
        model: Optional[str] = None,
        version: Optional[str] = None,
    ) -> Optional[FirmwareEntry]:
        """Copia firmware al HDD, verifica SHA-256 y lo registra en la DB."""
        if self.storage.limited_mode:
            return None

        # 1. Verificar antes de copiar
        if not self.verify_checksum(source_path, expected_sha256):
            return None

        # 2. Copiar al HDD (firmware_dir)
        target_path = self.storage.paths.firmware_dir / source_path.name
        try:
            shutil.copy2(source_path, target_path)
        except OSError:
            return None

        # 3. Registrar en DB
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        size = target_path.stat().st_size

        with self.db.connection:
            cursor = self.db.connection.execute(
                "INSERT INTO firmware_catalog "
                "(filename, rel_path, sha256, size_bytes, model, version, created_at, last_verified_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    target_path.name,
                    str(target_path.name), # Ruta relativa al firmware_dir
                    expected_sha256,
                    size,
                    model,
                    version,
                    now,
                    now,
                ),
            )
            entry_id = cursor.lastrowid

        return FirmwareEntry(
            id=entry_id,
            filename=target_path.name,
            rel_path=str(target_path.name),
            sha256=expected_sha256,
            size_bytes=size,
            model=model,
            version=version,
            created_at=now,
            last_verified_at=now,
        )

    def stage_firmware(self, entry: FirmwareEntry) -> Optional[Path]:
        """Copia firmware desde HDD a staging en NVMe."""
        if self.storage.limited_mode:
            return None

        source = self.storage.paths.firmware_dir / entry.rel_path
        if not source.exists():
            return None

        # Verificar integridad antes de staging
        if not self.verify_checksum(source, entry.sha256):
            return None

        try:
            target = self.storage.paths.staging_dir / entry.filename
            shutil.copy2(source, target)
            return target
        except OSError:
            return None

    def clean_staging(self) -> None:
        """Borra el contenido del directorio de staging."""
        if self.storage.paths.staging_dir.exists():
            for item in self.storage.paths.staging_dir.iterdir():
                if item.is_file():
                    item.unlink()
