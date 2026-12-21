"""Pruebas de la interfaz de OpenMobile Suite."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QPushButton

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.sections import SECTIONS
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
from openmobile.services.audit_service import AuditService
from openmobile.services.device_service import DeviceService
from openmobile.services.home_service import HomeService
from openmobile.ui.main_window import MainWindow
from openmobile.ui.theme import DARK_THEME
from openmobile.ui.views import DevicesView, HomeView, SettingsView

EXPECTED_TITLES = [
    "Inicio",
    "Dispositivos",
    "Diagnóstico",
    "Firmware",
    "Administrador de datos",
    "Herramientas Android",
    "Laboratorio multimarca",
    "Electrónica",
    "Servicio técnico",
    "Recuperación",
    "Configuración",
]


def test_sections_definition_matches_prompt() -> None:
    assert [section.title for section in SECTIONS] == EXPECTED_TITLES


def test_sidebar_has_all_sections(
    qtbot, tmp_storage: StorageManager, home_service: HomeService, device_service: DeviceService
) -> None:
    window = MainWindow(tmp_storage, home_service, device_service=device_service)
    qtbot.addWidget(window)

    assert window.nav_list.count() == len(EXPECTED_TITLES) == len(SECTIONS)
    titles = [window.nav_list.item(i).text() for i in range(window.nav_list.count())]
    assert titles == EXPECTED_TITLES
    assert window.stack.count() == len(SECTIONS)


def test_navigation_switches_views(
    qtbot, tmp_storage: StorageManager, home_service: HomeService, device_service: DeviceService
) -> None:
    window = MainWindow(tmp_storage, home_service, device_service=device_service)
    qtbot.addWidget(window)

    assert window.stack.currentIndex() == 0
    for index in range(1, len(SECTIONS)):
        window.nav_list.setCurrentRow(index)
        assert window.stack.currentIndex() == index
        assert window.stack.currentWidget() is window.views[index]


def test_home_shows_real_empty_state(
    qtbot, tmp_storage: StorageManager, home_service: HomeService, device_service: DeviceService
) -> None:
    window = MainWindow(tmp_storage, home_service, device_service=device_service)
    qtbot.addWidget(window)
    home = window.views[0]
    assert isinstance(home, HomeView)

    assert home.device_label.text() == "Sin dispositivo conectado"
    assert home.manufacturer_label.text() == "Fabricante: —"
    assert home.model_label.text() == "Modelo: —"
    assert "Desconectado" in home.connection_label.text()
    assert "Plugins de fabricante cargados: 9" in home.plugins_label.text()
    assert home.operations_list.count() == 0
    assert home.empty_history_label.isHidden() is False
    assert home.operations_list.isHidden() is True


def test_home_shows_audit_history(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter, home_service: HomeService, device_service: DeviceService
) -> None:
    AuditService(db).log("test_action", "ok", target="device-1")

    window = MainWindow(tmp_storage, home_service, device_service=device_service)
    qtbot.addWidget(window)
    home = window.views[0]
    assert isinstance(home, HomeView)

    assert home.operations_list.count() == 1
    item = home.operations_list.item(0)
    assert item is not None
    assert "test_action" in item.text()
    assert "device-1" in item.text()
    assert home.empty_history_label.isHidden() is True


def test_normal_storage_banner(
    qtbot, tmp_storage: StorageManager, home_service: HomeService, device_service: DeviceService
) -> None:
    window = MainWindow(tmp_storage, home_service, device_service=device_service)
    qtbot.addWidget(window)

    assert window.storage_banner.objectName() == "BannerOk"
    assert "Almacenamiento disponible" in window.storage_banner.text()


def test_limited_mode_banner_and_volume_views(
    qtbot, limited_storage: StorageManager, db: SQLiteAdapter, device_service: DeviceService
) -> None:
    assert limited_storage.check_storage() is False
    try:
        manager = PluginManager()
        manager.discover()
        service = HomeService(AuditService(db), manager, limited_storage, device_service=device_service)
        window = MainWindow(limited_storage, service, device_service=device_service)
        qtbot.addWidget(window)

        assert window.storage_banner.objectName() == "BannerLimited"
        assert "Modo limitado" in window.storage_banner.text()

        from openmobile.ui.firmware_view import FirmwareView
        firmware = window.views[3]
        assert isinstance(firmware, FirmwareView)
        # En modo limitado debe tener el warning y el botón deshabilitado
        assert firmware.flash_button.isEnabled() is False
        warning = firmware.findChild(QLabel, "LimitedWarning")
        assert warning is not None

        devices = window.views[1]
        assert isinstance(devices, DevicesView)
    finally:
        pass


def test_reports_view_exists_and_has_content(
    qtbot, tmp_storage: StorageManager, home_service: HomeService, device_service: DeviceService
) -> None:
    window = MainWindow(tmp_storage, home_service, device_service=device_service)
    qtbot.addWidget(window)

    # La sección 2 (índice 2) es el informe de diagnóstico (Etapa 4)
    reports = window.views[2]
    assert reports is not None
    # ReportsView no es ModulePlaceholderView, tiene contenido propio
    from openmobile.ui.reports_view import ReportsView
    assert isinstance(reports, ReportsView)

    # Verificamos que la vista tiene etiquetas esperadas
    title = reports.findChild(QLabel, "SectionTitle")
    assert title is not None
    assert title.text() == "Reportes Técnicos"

    # Verificar existencia de botones
    assert reports.findChild(QPushButton, "")


def test_settings_view_shows_real_paths(
    qtbot, tmp_storage: StorageManager, home_service: HomeService, device_service: DeviceService
) -> None:
    window = MainWindow(tmp_storage, home_service, device_service=device_service)
    qtbot.addWidget(window)
    settings = window.views[-1]
    assert isinstance(settings, SettingsView)

    assert str(tmp_storage.paths.data_root) in settings.paths_label.text()
    assert str(tmp_storage.paths.db_path) in settings.paths_label.text()
    assert "Modo normal" in settings.storage_state_label.text()


def test_module_list_items_match_section_titles_without_etapa(
    qtbot, tmp_storage: StorageManager, home_service: HomeService, device_service: DeviceService
) -> None:
    window = MainWindow(tmp_storage, home_service, device_service=device_service)
    qtbot.addWidget(window)

    home = window.views[0]
    assert home.modules_list is not None

    item_texts = [home.modules_list.item(i).text() for i in range(home.modules_list.count())]
    assert item_texts == EXPECTED_TITLES[1:]

    for text in item_texts:
        assert "Etapa" not in text
        assert "etapa" not in text
        assert "·" not in text


def test_no_visible_label_or_item_mentions_etapa(
    qtbot, tmp_storage: StorageManager, home_service: HomeService, device_service: DeviceService
) -> None:
    window = MainWindow(tmp_storage, home_service, device_service=device_service)
    qtbot.addWidget(window)

    offending: list[str] = []
    for widget in window.findChildren(QLabel):
        text = widget.text()
        if "etapa" in text.casefold():
            offending.append(f"QLabel objectName={widget.objectName()!r} text={text!r}")

    for i in range(window.nav_list.count()):
        item = window.nav_list.item(i)
        assert item is not None
        if "etapa" in item.text().casefold():
            offending.append(f"NavList item text={item.text()!r}")

    assert offending == [], offending


def test_dark_theme_covers_native_controls() -> None:
    required_selectors = [
        "QLineEdit",
        "QPlainTextEdit",
        "QComboBox",
        "QPushButton",
        "QTableWidget",
        "QTabBar",
        "QTabWidget",
        "QHeaderView",
        "QScrollArea",
    ]
    for selector in required_selectors:
        assert selector in DARK_THEME, f"Falta regla de tema para {selector}"
