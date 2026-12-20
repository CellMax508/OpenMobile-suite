"""Aplicación OpenMobile Suite: inicializa storage, DB, plugins y UI."""

from __future__ import annotations

import logging
import sqlite3
import sys
from logging.handlers import RotatingFileHandler

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QMessageBox

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.platform_support import (
    is_windows,
    is_windows_legacy,
    unsupported_windows_message,
)
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
from openmobile.services.audit_service import AuditService
from openmobile.services.config_service import ConfigService
from openmobile.services.device_service import DeviceService
from openmobile.services.home_service import HomeService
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
    """Orquesta el arranque: storage -> DB -> plugins -> UI."""

    def __init__(self, argv: list[str], *, self_test: bool = False) -> None:
        self._argv = argv
        self._self_test = self_test
        self._storage = StorageManager()
        self._db: SQLiteAdapter | None = None
        self._audit: AuditService | None = None
        self._config: ConfigService | None = None
        self._device_service: DeviceService | None = None
        self._plugins = PluginManager()
        self._app: QApplication | None = None
        self._window: MainWindow | None = None

    def run(self) -> int:
        # 0. Rechazar Windows anterior a Windows 10 (sin traceback, mensaje claro).
        if is_windows() and is_windows_legacy():
            message = unsupported_windows_message()
            print(message, file=sys.stderr)
            try:
                QApplication.instance() or QApplication(self._argv)
                QMessageBox.critical(None, "OpenMobile Suite — Sistema no soportado", message)
            except Exception:
                # Si el entorno gráfico no está disponible, solo el mensaje de consola basta.
                pass
            return 1

        # 1. Verificar storage (modo limitado si el HDD no está disponible).
        available = self._storage.check_storage()
        logger.info(
            "Storage disponible=%s, limited_mode=%s",
            available,
            self._storage.limited_mode,
        )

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

        # 5. Descubrir plugins de fabricante.
        self._plugins.discover()
        logger.info("Plugins de fabricante cargados: %d", len(self._plugins.plugins))

        # 6. Registrar el arranque en auditoría.
        self._audit = AuditService(self._db)
        self._config = ConfigService(self._db)
        self._record_startup(available)

        # 7. Servicio de dispositivos: polling, monitor udev e historial.
        self._device_service = DeviceService(
            self._db, self._audit, self._config
        )
        self._device_service.start()
        logger.info("Servicio de detección de dispositivos iniciado")

        # Wire el servicio de auditoría en el gestor de plugins para que install /
        # remove / reload queden registrados (se crea después de los plugins).
        self._plugins._audit = self._audit

        # En modo self-test (--self-test) no se abre la UI: solo se verifica que
        # el arranque completo (storage, DB, plugins, detección) funciona y se sale.
        if self._self_test:
            logger.info("Autoevaluación headless completada correctamente")
            return 0

        # 8. UI.
        home = HomeService(
            self._audit, self._plugins, self._storage, device_service=self._device_service
        )
        self._app = QApplication(self._argv)
        self._app.setStyle("Fusion")

        dark_palette = QPalette()
        dark_palette.setColor(QPalette.ColorRole.Window, QColor("#15171c"))
        dark_palette.setColor(QPalette.ColorRole.WindowText, QColor("#e6e8ec"))
        dark_palette.setColor(QPalette.ColorRole.Base, QColor("#1c1f26"))
        dark_palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#232833"))
        dark_palette.setColor(QPalette.ColorRole.Text, QColor("#e6e8ec"))
        dark_palette.setColor(QPalette.ColorRole.Button, QColor("#232833"))
        dark_palette.setColor(QPalette.ColorRole.ButtonText, QColor("#e6e8ec"))
        dark_palette.setColor(QPalette.ColorRole.Highlight, QColor("#4f8cff"))
        dark_palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
        dark_palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#232833"))
        dark_palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#e6e8ec"))

        for group in (
            QPalette.ColorGroup.Disabled,
            QPalette.ColorGroup.Inactive,
        ):
            dark_palette.setColor(group, QPalette.ColorRole.WindowText, QColor("#7a828e"))
            dark_palette.setColor(group, QPalette.ColorRole.Text, QColor("#7a828e"))
            dark_palette.setColor(group, QPalette.ColorRole.ButtonText, QColor("#7a828e"))
            dark_palette.setColor(group, QPalette.ColorRole.Base, QColor("#181a20"))
            dark_palette.setColor(group, QPalette.ColorRole.Window, QColor("#181a20"))

        self._app.setPalette(dark_palette)

        self._window = MainWindow(
            self._storage,
            home,
            device_service=self._device_service,
            plugin_manager=self._plugins,
        )
        self._window.show()

        exit_code = self._app.exec()
        return int(exit_code) if exit_code is not None else 0

    def _record_startup(self, available: bool) -> None:
        if self._db is None or self._audit is None:
            return
        try:
            self._db.save_storage_state(
                str(self._storage.paths.data_root),
                self._storage.writable,
                self._storage.limited_mode,
            )
            result = "ok" if available else "limited_mode"
            self._audit.log(
                "storage_check",
                result,
                target=str(self._storage.paths.data_root),
            )
            self._audit.log(
                "app_start",
                "ok",
                details=f"plugins={len(self._plugins.plugins)}",
            )
        except sqlite3.Error as exc:
            logger.warning("No se pudo registrar el arranque en auditoría: %s", exc)

    def shutdown(self) -> None:
        # 1. Detener la detección de dispositivos primero (cierra sesiones
        # activas y registra device_disconnected con la última identificación).
        if self._device_service is not None:
            self._device_service.stop()
        # 2. Registrar el cierre en auditoría.
        if self._audit is not None:
            try:
                self._audit.log("app_stop", "ok")
            except sqlite3.Error as exc:
                logger.warning("No se pudo registrar el cierre en auditoría: %s", exc)
        if self._db is not None:
            self._db.close()
        logger.info("Aplicación finalizada.")
