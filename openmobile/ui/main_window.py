"""Ventana principal con sidebar de 10 secciones y navegación."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from openmobile.core.sections import SECTIONS
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
from openmobile.services.device_service import DeviceService
from openmobile.services.home_service import HomeService
from openmobile.ui.theme import DARK_THEME
from openmobile.ui.views import DevicesView, HomeView, SettingsView, build_section_view


class MainWindow(QMainWindow):
    """Ventana principal de OpenMobile Suite."""

    def __init__(
        self,
        storage: StorageManager,
        home_service: HomeService,
        device_service: DeviceService | None = None,
        plugin_manager: PluginManager | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._storage = storage
        self._home_service = home_service
        self._device_service = device_service
        self._plugin_manager = plugin_manager

        self.setWindowTitle("OpenMobile Suite")
        self.resize(1280, 820)
        self.setMinimumSize(1000, 640)
        self.setStyleSheet(DARK_THEME)

        central = QWidget()
        central.setObjectName("Root")
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- Sidebar ---
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(240)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)

        app_title = QLabel("OpenMobile Suite")
        app_title.setObjectName("AppTitle")
        sidebar_layout.addWidget(app_title)

        tagline = QLabel("Servicio técnico móvil")
        tagline.setObjectName("AppTagline")
        sidebar_layout.addWidget(tagline)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("NavList")
        for section in SECTIONS:
            self.nav_list.addItem(section.title)
        sidebar_layout.addWidget(self.nav_list, stretch=1)
        root_layout.addWidget(sidebar)

        # --- Contenido ---
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self.stack = QStackedWidget()
        self.views: list[QWidget] = []
        for section in SECTIONS:
            view = build_section_view(
                section,
                home_service,
                storage,
                device_service=self._device_service,
                plugin_manager=self._plugin_manager,
            )
            self.views.append(view)
            self.stack.addWidget(view)
        content_layout.addWidget(self.stack, stretch=1)

        self.storage_banner = QLabel()
        self.storage_banner.setObjectName("StorageBanner")
        self.storage_banner.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.storage_banner.setFixedHeight(32)
        content_layout.addWidget(self.storage_banner)

        root_layout.addWidget(content, stretch=1)

        self.nav_list.currentRowChanged.connect(self._on_nav_changed)
        self._refresh_banner()
        self.nav_list.setCurrentRow(0)

        # Cuando el gestor de plugins cambia (install/remove/reload desde
        # SettingsView), refrescar Inicio y VendorLabView sin recrear MainWindow.
        if self._plugin_manager is not None:
            self._plugin_manager.plugins_changed.connect(self._on_plugins_changed)

    def _on_plugins_changed(self) -> None:
        """Refresca las vistas que dependen de los plugins (Inicio y VendorLabView)."""
        home = self.views[0]
        if isinstance(home, HomeView):
            home.reload()
        vendor_lab = next(
            (v for v in self.views if type(v).__name__ == "VendorLabView"), None
        )
        if vendor_lab is not None and hasattr(vendor_lab, "_reload_plugins"):
            vendor_lab._reload_plugins()

    def _on_nav_changed(self, index: int) -> None:
        if index < 0 or index >= len(self.views):
            return
        self.stack.setCurrentIndex(index)
        view = self.views[index]
        if isinstance(view, HomeView):
            view.reload()
        elif isinstance(view, DevicesView):
            view.reload()
        elif isinstance(view, SettingsView):
            view.refresh()

    def _refresh_banner(self) -> None:
        data_root = str(self._storage.paths.data_root)
        if self._storage.limited_mode:
            self.storage_banner.setObjectName("BannerLimited")
            self.storage_banner.setText(
                f"Modo limitado: almacenamiento de volumen no disponible ({data_root}). "
                "Firmware, backups y adjuntos deshabilitados."
            )
        else:
            self.storage_banner.setObjectName("BannerOk")
            self.storage_banner.setText(f"Almacenamiento disponible: {data_root}")

        style = self.storage_banner.style()
        style.unpolish(self.storage_banner)
        style.polish(self.storage_banner)

    def storage_limited(self) -> bool:
        """Devuelve True si la aplicación está en modo limitado."""
        return self._storage.limited_mode
