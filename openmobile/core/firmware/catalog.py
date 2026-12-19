"""Servicios para gestión de catálogo de firmware."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Optional

from openmobile.core.storage import StorageManager


class FirmwareCatalog:
    """Catálogo de firmware basado en almacenamiento híbrido."""

    def __init__(self, storage: StorageManager) -> None:
        self.storage = storage

    def verify_checksum(self, file_path: Path, expected_sha256: str) -> bool:
        """Verifica SHA-256 de un archivo."""
        sha256_hash = hashlib.sha256()
        try:
            with open(file_path, "rb") as f:
                for byte_block in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(byte_block)
            return sha256_hash.hexdigest() == expected_sha256
        except OSError:
            return False

    def stage_firmware(self, firmware_path: Path) -> Optional[Path]:
        """Copia firmware desde HDD a staging en NVMe."""
        if self.storage.limited_mode:
            return None

        try:
            target = self.storage.paths.staging_dir / firmware_path.name
            # Copia simple por ahora, se podría mejorar a streaming si fuera grande
            import shutil
            shutil.copy2(firmware_path, target)
            return target
        except OSError:
            return None
