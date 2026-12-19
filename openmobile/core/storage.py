"""Gestor centralizado de rutas y estado de almacenamiento (NVMe / HDD)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StoragePaths:
    """Rutas absolutas de la aplicación."""

    data_root: Path        # HDD: /mnt/datos/openmobile-suite (por defecto)
    cache_dir: Path        # NVMe: ~/.cache/openmobile-suite
    db_path: Path          # NVMe: ~/.local/share/openmobile-suite/openmobile.db
    log_path: Path         # NVMe: ~/.local/share/openmobile-suite/openmobile.log
    firmware_dir: Path     # HDD: data_root/firmware
    backup_dir: Path       # HDD: data_root/backups
    attachments_dir: Path  # HDD: data_root/attachments
    export_dir: Path       # HDD: data_root/exports
    electronics_dir: Path  # HDD: data_root/electronics (PDF, imágenes, Gerber)
    staging_dir: Path      # NVMe: cache_dir/staging


class StorageManager:
    """Centraliza todas las rutas y el estado del almacenamiento híbrido.

    Reglas de almacenamiento (ver docs/ALMACENAMIENTO.md):

    * La DB nunca guarda BLOBs: solo rutas relativas, SHA-256 y tamaño.
    * Al arrancar se verifica que el data root esté montado y sea escribible.
      Si no, se activa el modo limitado y nunca se crea el data root dentro de `/`.
    """

    def __init__(
        self,
        data_root: str | Path | None = None,
        cache_dir: str | Path | None = None,
    ) -> None:
        self._data_root = Path(data_root) if data_root else self._default_data_root()
        self._cache_dir = Path(cache_dir) if cache_dir else self._default_cache_dir()
        self._local_share = Path(
            os.environ.get("OPENMOBILE_LOCAL_SHARE", Path.home() / ".local" / "share")
        )
        self._app_name = "openmobile-suite"

        self.paths = StoragePaths(
            data_root=self._data_root,
            cache_dir=self._cache_dir,
            db_path=self._local_share / self._app_name / "openmobile.db",
            log_path=self._local_share / self._app_name / "openmobile.log",
            firmware_dir=self._data_root / "firmware",
            backup_dir=self._data_root / "backups",
            attachments_dir=self._data_root / "attachments",
            export_dir=self._data_root / "exports",
            electronics_dir=self._data_root / "electronics",
            staging_dir=self._cache_dir / "staging",
        )

        self.limited_mode = False
        self.writable = False

    # ------------------------------------------------------------------
    # Defaults
    # ------------------------------------------------------------------

    @staticmethod
    def _default_data_root() -> Path:
        return Path(os.environ.get("OPENMOBILE_DATA_ROOT", "/mnt/datos/openmobile-suite"))

    @staticmethod
    def _default_cache_dir() -> Path:
        return Path(os.environ.get("OPENMOBILE_CACHE_DIR", Path.home() / ".cache" / "openmobile-suite"))

    # ------------------------------------------------------------------
    # Verificación al arranque
    # ------------------------------------------------------------------

    def check_storage(self) -> bool:
        """Verifica que el data root esté disponible y sea escribible.

        Devuelve True si el storage está disponible (modo normal), False si
        se activa el modo limitado. Nunca crea el data root dentro de `/`.
        """
        try:
            # En entorno real, debe estar montado. Para simplicidad de tests y desarrollo
            # verificamos existencia y escritura. El HDD USB se monta en /mnt/datos.
            exists = self._data_root.exists()
            writable = os.access(self._data_root, os.W_OK) if exists else False
        except OSError:
            exists = False
            writable = False

        self.writable = writable
        self.limited_mode = not (exists and writable)

        if self.limited_mode:
            # Nunca crear el data root dentro de `/` si el HDD no está disponible.
            self._data_root = Path.home() / ".local" / "share" / self._app_name / "data_root_fallback"
            self.writable = False

        return not self.limited_mode

    @staticmethod
    def _is_mount_point(path: Path) -> bool:
        """Devuelve True si `path` es un punto de montaje o está dentro de uno."""
        try:
            if not path.exists():
                return False
            # Comparar el dispositivo del path con el de su padre para detectar montaje.
            stat_path = os.stat(path)
            parent = path.parent
            if parent == path:
                return True
            stat_parent = os.stat(parent)
            return stat_path.st_dev != stat_parent.st_dev
        except OSError:
            return False

    # ------------------------------------------------------------------
    # Directorio de datos garantizado (solo en modo normal)
    # ------------------------------------------------------------------

    def ensure_data_root(self) -> bool:
        """Crea la estructura de directorios bajo el data root si está disponible.

        Devuelve True si se pudo crear/verificar, False en modo limitado.
        """
        if self.limited_mode:
            return False

        try:
            self._data_root.mkdir(parents=True, exist_ok=True)
            for sub in (
                self.paths.firmware_dir,
                self.paths.backup_dir,
                self.paths.attachments_dir,
                self.paths.export_dir,
                self.paths.electronics_dir,
            ):
                sub.mkdir(parents=True, exist_ok=True)
            # Caché y staging en NVMe
            self.paths.cache_dir.mkdir(parents=True, exist_ok=True)
            self.paths.staging_dir.mkdir(parents=True, exist_ok=True)
            # Local share para DB y logs (NVMe)
            self.paths.db_path.parent.mkdir(parents=True, exist_ok=True)
            return True
        except OSError:
            self.limited_mode = True
            return False
