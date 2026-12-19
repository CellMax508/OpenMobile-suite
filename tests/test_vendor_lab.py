"""Pruebas de la vista Laboratorio multimarca (ETAPA 7)."""

from __future__ import annotations

import shutil

import pytest
from PySide6.QtWidgets import QLabel, QListWidget, QPushButton, QTextEdit

from openmobile.core.sections import SECTIONS, Section
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
from openmobile.services.audit_service import AuditService
from openmobile.services.home_service import HomeService
from openmobile.ui.vendor_lab_view import VendorLabView

VENDOR_LAB_SECTION = Section(
    key="vendor_lab",
    title="Laboratorio multimarca",
    stage="7",
    description="Plugins por fabricante: Motorola, Samsung, Xiaomi, Pixel y OnePlus.",
)


def _section_by_key(sections, key: str) -> Section:
    for section in sections:
        if section.key == key:
            return section
    raise AssertionError(f"Sección {key!r} no encontrada")


def _make_service(storage: StorageManager) -> HomeService:
    manager = PluginManager()
    manager.discover()
    db_path = storage.paths.db_path.parent / "test.db"
    return HomeService(AuditService(db_path), manager, storage)


def _build_view(qtbot, section: Section, storage: StorageManager) -> VendorLabView:
    service = _make_service(storage)
    view = VendorLabView(section, service, storage)
    qtbot.addWidget(view)
    return view


def test_section_registered() -> None:
    assert _section_by_key(SECTIONS, "vendor_lab") == VENDOR_LAB_SECTION


def test_vendor_lab_view_lists_plugins(
    qtbot, tmp_storage: StorageManager
) -> None:
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    assert view._plugins_list.count() >= 2
    ids = [view._plugins_list.item(i).text() for i in range(view._plugins_list.count())]
    assert any("Pixel" in text for text in ids)
    assert any("Motorola" in text for text in ids)


def test_vendor_lab_view_shows_metadata_and_capabilities(
    qtbot, tmp_storage: StorageManager
) -> None:
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    # Seleccionar el plugin de Pixel si está disponible.
    for index in range(view._plugins_list.count()):
        if "Pixel" in view._plugins_list.item(index).text():
            view._plugins_list.setCurrentRow(index)
            break

    detail_widget = view._detail_layout.itemAt(0).widget()
    assert detail_widget is not None

    title_label = detail_widget.findChild(QLabel, "CardTitle")
    assert title_label is not None
    assert "Pixel" in title_label.text()

    capabilities_labels = detail_widget.findChildren(QLabel, "MutedLabel")
    capabilities_label = next(
        (lbl for lbl in capabilities_labels if "Capacidades:" in lbl.text()), None
    )
    assert capabilities_label is not None
    assert "Capacidades:" in capabilities_label.text()


def test_vendor_lab_view_firmware_sources_and_notices(
    qtbot, tmp_storage: StorageManager
) -> None:
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    # Elegir Motorola.
    for index in range(view._plugins_list.count()):
        if "Motorola" in view._plugins_list.item(index).text():
            view._plugins_list.setCurrentRow(index)
            break

    detail_widget = view._detail_layout.itemAt(0).widget()
    assert detail_widget is not None

    sources_list = detail_widget.findChild(QListWidget, "DataList")
    assert sources_list is not None
    assert sources_list.count() >= 1
    assert any("http" in sources_list.item(i).text() for i in range(sources_list.count()))

    notices_edit = detail_widget.findChild(QTextEdit, "NoticesEdit")
    assert notices_edit is not None
    assert notices_edit.toPlainText() != ""


def test_vendor_lab_limited_mode_disables_volume_actions(
    qtbot, limited_storage: StorageManager
) -> None:
    limited_storage.check_storage()
    assert limited_storage.limited_mode is True

    view = _build_view(qtbot, VENDOR_LAB_SECTION, limited_storage)
    view.show()

    warning = view.findChild(QLabel, "LimitedWarning")
    assert warning is not None
    assert warning.isVisible()

    # Las acciones que requieren volumen deben estar deshabilitadas.
    view._plugins_list.setCurrentRow(0)
    detail_widget = view._detail_layout.itemAt(0).widget()
    assert detail_widget is not None
    detect_button = detail_widget.findChild(QPushButton)
    assert detect_button is not None
    assert detect_button.isEnabled() is False


def test_vendor_lab_normal_mode_enables_actions(
    qtbot, tmp_storage: StorageManager
) -> None:
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    warning = view.findChild(QLabel, "LimitedWarning")
    assert warning is not None
    assert warning.isVisible() is False

    view._plugins_list.setCurrentRow(0)
    detail_widget = view._detail_layout.itemAt(0).widget()
    assert detail_widget is not None
    detect_button = detail_widget.findChild(QPushButton)
    assert detect_button is not None
    assert detect_button.isEnabled() is True


def test_vendor_lab_detection_with_properties_dict() -> None:
    from openmobile.plugins.motorola import MotorolaPlugin
    from openmobile.plugins.pixel import PixelPlugin

    pixel = PixelPlugin()
    motorola = MotorolaPlugin()

    assert pixel.detect(
        {
            "ro.product.manufacturer": "Google",
            "ro.product.model": "Pixel 8",
            "ro.product.brand": "google",
            "ro.product.device": "shiba",
        }
    ) is True

    assert motorola.detect(
        {
            "ro.product.manufacturer": "Motorola",
            "ro.product.model": "moto g14",
            "ro.product.brand": "motorola",
            "ro.product.device": "devon",
        }
    ) is True

    assert pixel.detect(
        {
            "ro.product.manufacturer": "Motorola",
            "ro.product.model": "moto g14",
            "ro.product.brand": "motorola",
        }
    ) is False

    assert motorola.detect(
        {
            "ro.product.manufacturer": "Google",
            "ro.product.model": "Pixel 8",
            "ro.product.brand": "google",
        }
    ) is False

    assert pixel.detect({}) is False
    assert motorola.detect({}) is False


# ------------------------------------------------------------------
# Pruebas de integración (requieren dispositivo real; salta si no hay)
# ------------------------------------------------------------------

@pytest.mark.integration
def test_vendor_lab_integration_detects_real_device_properties(tmp_path, monkeypatch):
    """Si hay un dispositivo real conectado, sus propiedades se usan para detección.

    Salta si no hay dispositivo real detectado por adb/fastboot/usb. No simula
    hardware.
    """
    if not shutil.which("adb") and not shutil.which("fastboot"):
        pytest.skip("No hay adb ni fastboot instalados")

    from openmobile.adapters.adb_adapter import AdbAdapter
    from openmobile.adapters.commands import run_command

    listing = AdbAdapter(runner=run_command).list_devices()
    if listing.error is not None or not listing.devices:
        pytest.skip("No hay dispositivos reales conectados")

    device = listing.devices[0]
    properties, _ = AdbAdapter(runner=run_command).getprop(device.serial)

    from openmobile.plugins.motorola import MotorolaPlugin
    from openmobile.plugins.pixel import PixelPlugin

    pixel = PixelPlugin()
    motorola = MotorolaPlugin()

    # Al menos uno de los plugins debe devolver un booleano real (no se asume
    # qué fabricante está conectado).
    assert isinstance(pixel.detect(properties), bool)
    assert isinstance(motorola.detect(properties), bool)
