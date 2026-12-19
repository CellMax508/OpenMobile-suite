"""Aplicación OpenMobile Suite: inicializa storage, DB y UI."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from PySide6.QtWidgets import QApplication

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.storage import StorageManager
from openmobile.ui.main_window import MainWindow

logger = logging.getLogger("openmobile")


def configure_logging(storage: StorageManager) -> None:
    """Configura logging con rotación en NVMe (local share)."""
    log_path = storage.paths.log_path
    log_path.parent.mkdir(parents=True, exist_ok=True)

    handler = RotatingFileHandler(
        log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    root.addHandler(logging.StreamHandler(sys.stdout))


class OpenMobileApp:
    """Orquesta el arranque: storage -> DB -> UI."""

    def __init__(self, argv: list[str]) -> None:
        self._argv = argv
        self._storage = StorageManager()
        self._db: SQLiteAdapter | None = None
        self._app: QApplication | None = None
        self._window: MainWindow | None = None

    def run(self) -> int:
        # 1. Verificar storage (modo limitado si el HDD no está disponible).
        available = self._storage.check_storage()
        logger.info("Storage disponible=%s, limited_mode=%s", available, self._storage.limited_mode)

        # 2. Configurar logging (NVMe).
        try:
            configure_logging(self._storage)
        except OSError as exc:
            # Si no se puede escribir el log, se sigue por stdout.
            logging.basicConfig(level=logging.INFO, stream=sys.stdout)
            logger.warning("No se pudo configurar logging en archivo: %s", exc)

        # 3. Crear estructura de directorios (solo si no es modo limitado).
        self._storage.ensure_data_root()

        # 4. Abrir SQLite y aplicar migración inicial.
        self._db = SQLiteAdapter(self._storage)
        self._db.connect()
        logger.info("Base de datos abierta: %s", self._storage.paths.db_path)

        # 5. UI.
        self._app = QApplication(self._argv)
        self._window = MainWindow(self._storage)
        self._window.show()

        exit_code = self._app.exec()
        return int(exit_code) if exit_code is not None else 0

    def shutdown(self) -> None:
        if self._db is not None:
            self._db.close()
        logger.info("Aplicación finalizada.")
