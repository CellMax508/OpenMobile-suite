"""Pruebas de la vista Laboratorio multimarca (ETAPA 7)."""

from __future__ import annotations

import shutil

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QLineEdit, QListWidget, QPushButton, QTextEdit

from openmobile.core.sections import SECTIONS, Section
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
from openmobile.plugins.motorola import MotorolaPlugin
from openmobile.plugins.pixel import PixelPlugin
from openmobile.services.audit_service import AuditService
from openmobile.services.device_service import DeviceService
from openmobile.services.home_service import HomeService
from openmobile.ui.vendor_lab_view import PluginCard, VendorLabView

VENDOR_LAB_SECTION = Section(
    key="vendor_lab",
    title="Laboratorio multimarca",
    stage="7",
    description=(
        "Plugins por fabricante: Motorola, Samsung, Xiaomi, Pixel, OnePlus, "
        "OPPO, Sony, Nothing y Apple/iPhone."
    ),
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


def _find_prop_edit(card, prop: str) -> QLineEdit:
    return card._edits[prop]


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

    detail_widget = view._detail_stack.currentWidget()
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

    detail_widget = view._detail_stack.currentWidget()
    assert detail_widget is not None

    sources_list = detail_widget.findChild(QListWidget, "DataList")
    assert sources_list is not None
    assert sources_list.count() >= 1
    assert any("http" in sources_list.item(i).text() for i in range(sources_list.count()))

    notices_edit = detail_widget.findChild(QTextEdit, "NoticesEdit")
    assert notices_edit is not None
    assert notices_edit.toPlainText() != ""


def test_vendor_lab_limited_mode_keeps_detection_enabled(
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
    detail_widget = view._detail_stack.currentWidget()
    assert detail_widget is not None
    detect_button = detail_widget.findChild(QPushButton)
    assert detect_button is not None
    # La detección es en memoria y no requiere volumen: permanece habilitada.
    assert detect_button.isEnabled() is True


def test_vendor_lab_normal_mode_enables_actions(
    qtbot, tmp_storage: StorageManager
) -> None:
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    warning = view.findChild(QLabel, "LimitedWarning")
    assert warning is not None
    assert warning.isVisible() is False

    view._plugins_list.setCurrentRow(0)
    detail_widget = view._detail_stack.currentWidget()
    assert detail_widget is not None
    detect_button = detail_widget.findChild(QPushButton)
    assert detect_button is not None
    assert detect_button.isEnabled() is True


def test_vendor_lab_detection_with_properties_dict() -> None:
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


def test_vendor_lab_empty_properties_detects_nothing(
    qtbot, tmp_storage: StorageManager
) -> None:
    """Con propiedades vacías el botón de detección da 'No detectado' en ambos plugins."""
    for plugin_cls in (PixelPlugin, MotorolaPlugin):
        view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)
        card = _card_for_plugin(view, plugin_cls().metadata.display_name.split()[0])
        assert card is not None
        # Sin propiedades ingresadas, la detección no debe coincidir.
        detect_button = card.findChild(QPushButton)
        assert detect_button is not None
        qtbot.mouseClick(detect_button, Qt.MouseButton.LeftButton)
        assert "No detectado" in card._detect_result.text()


def _card_for_plugin(view: VendorLabView, name: str) -> PluginCard | None:
    """Devuelve la tarjeta de detalle del plugin cuyo nombre contiene `name`."""
    for index in range(view._plugins_list.count()):
        if name in view._plugins_list.item(index).text():
            view._plugins_list.setCurrentRow(index)
            return view._detail_stack.currentWidget()
    return None


def test_vendor_lab_detect_button_real_click_detected(
    qtbot, tmp_storage: StorageManager
) -> None:
    """Clic real en el botón de detección con propiedades que sí coinciden."""
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    card = _card_for_plugin(view, "Pixel")
    assert card is not None
    _find_prop_edit(card, "ro.product.manufacturer").setText("Google")
    _find_prop_edit(card, "ro.product.model").setText("Pixel 8")

    detect_button = card.findChild(QPushButton)
    assert detect_button is not None
    qtbot.mouseClick(detect_button, Qt.MouseButton.LeftButton)

    result = card._detect_result.text()
    assert "DETECTADO" in result


def test_vendor_lab_detect_button_real_click_not_detected(
    qtbot, tmp_storage: StorageManager
) -> None:
    """Clic real en el botón de detección con propiedades que no coinciden."""
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    card = _card_for_plugin(view, "Motorola")
    assert card is not None
    _find_prop_edit(card, "ro.product.manufacturer").setText("Google")
    _find_prop_edit(card, "ro.product.model").setText("Pixel 8")

    detect_button = card.findChild(QPushButton)
    assert detect_button is not None
    qtbot.mouseClick(detect_button, Qt.MouseButton.LeftButton)

    result = card._detect_result.text()
    assert "No detectado" in result


def test_vendor_lab_switch_cards_a_to_b_to_a(
    qtbot, tmp_storage: StorageManager
) -> None:
    """Cambiar de tarjeta Pixel → Motorola → Pixel sin RuntimeError (antes deleteLater)."""
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    # A: seleccionar tarjeta Pixel.
    card_a = _card_for_plugin(view, "Pixel")
    assert card_a is not None
    assert "Pixel" in card_a._plugin.metadata.display_name

    # B: seleccionar tarjeta Motorola.
    card_b = _card_for_plugin(view, "Motorola")
    assert card_b is not None
    assert card_b is not card_a
    assert "Motorola" in card_b._plugin.metadata.display_name

    # A de nuevo: la tarjeta Pixel debe seguir viva y funcionar.
    card_a_again = _card_for_plugin(view, "Pixel")
    assert card_a_again is card_a
    edit = _find_prop_edit(card_a_again, "ro.product.manufacturer")
    edit.setText("Google")
    detect_button = card_a_again.findChild(QPushButton)
    assert detect_button is not None
    qtbot.mouseClick(detect_button, Qt.MouseButton.LeftButton)
    assert "DETECTADO" in card_a_again._detect_result.text()


# ------------------------------------------------------------------
# Pruebas de PluginCard: detección USB y prefill con dispositivo real
# ------------------------------------------------------------------


def test_plugin_card_usb_detection_section_for_apple(
    qtbot, tmp_storage: StorageManager
) -> None:
    """La tarjeta de Apple muestra sección USB VID/PID (sin getprop)."""
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    card = None
    for index in range(view._plugins_list.count()):
        if "Apple" in view._plugins_list.item(index).text():
            view._plugins_list.setCurrentRow(index)
            card = view._detail_stack.currentWidget()
            break
    assert card is not None

    # Campos USB presentes y campos getprop ausentes.
    assert "usb.vendor_id" in card._usb_edits
    assert "usb.product_id" in card._usb_edits
    assert "ro.product.manufacturer" not in card._edits

    # Rellenar VID Apple y detectar.
    card._usb_edits["usb.vendor_id"].setText("05ac")
    detect_button = card.findChild(QPushButton)
    assert detect_button is not None
    qtbot.mouseClick(detect_button, Qt.MouseButton.LeftButton)
    assert "DETECTADO" in card._detect_result.text()


def test_vendor_lab_prefills_on_hotplug_and_detects_motorola(
    qtbot, tmp_storage: StorageManager, home_service: HomeService
) -> None:
    """Un móvil conectado después de crear la vista rellena y detecta sin reiniciar."""
    from openmobile.core.device import DetectedDevice, DeviceSnapshot

    manager = PluginManager()
    manager.discover()
    view = VendorLabView(
        VENDOR_LAB_SECTION, home_service, tmp_storage, plugin_manager=manager
    )
    qtbot.addWidget(view)

    card = _card_for_plugin(view, "Motorola")
    assert card is not None
    manufacturer_edit = _find_prop_edit(card, "ro.product.manufacturer")
    assert manufacturer_edit.text() == ""

    device = DetectedDevice(
        transport="adb",
        state="device",
        manufacturer="motorola",
        brand="motorola",
        model="moto g85 5G",
        product="malmo_gn",
        device="malmo",
        android_version="16",
    )
    service = home_service.device_service
    assert service is not None
    service.devices_changed.emit(DeviceSnapshot(devices=(device,)))

    assert manufacturer_edit.text() == "motorola"
    assert _find_prop_edit(card, "ro.product.brand").text() == "motorola"
    assert _find_prop_edit(card, "ro.product.device").text() == "malmo"

    detect_button = card.findChild(QPushButton)
    assert detect_button is not None
    qtbot.mouseClick(detect_button, Qt.MouseButton.LeftButton)
    assert "DETECTADO" in card._detect_result.text()


def test_plugin_card_passes_usb_fields_to_detect(
    qtbot, tmp_storage: StorageManager
) -> None:
    """Al hacer clic, detect() recibe usb.vendor_id / usb.product_id."""
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    card = None
    for index in range(view._plugins_list.count()):
        if "Apple" in view._plugins_list.item(index).text():
            view._plugins_list.setCurrentRow(index)
            card = view._detail_stack.currentWidget()
            break
    assert card is not None

    card._usb_edits["usb.vendor_id"].setText("0x05ac")
    card._usb_edits["usb.product_id"].setText("12a8")

    detect_button = card.findChild(QPushButton)
    assert detect_button is not None
    qtbot.mouseClick(detect_button, Qt.MouseButton.LeftButton)

    assert "DETECTADO" in card._detect_result.text()


def test_plugin_card_android_getprop_detection_unchanged(
    qtbot, tmp_storage: StorageManager
) -> None:
    """Los plugins Android siguen detectando por getprop (no se rompen)."""
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    # Pixel usa detección getprop.
    card = None
    for index in range(view._plugins_list.count()):
        if "Pixel" in view._plugins_list.item(index).text():
            view._plugins_list.setCurrentRow(index)
            card = view._detail_stack.currentWidget()
            break
    assert card is not None

    # Sin campos USB en tarjeta Android.
    assert "usb.vendor_id" not in card._usb_edits
    assert "ro.product.manufacturer" in card._edits

    card._edits["ro.product.manufacturer"].setText("Google")
    card._edits["ro.product.model"].setText("Pixel 8")

    detect_button = card.findChild(QPushButton)
    assert detect_button is not None
    qtbot.mouseClick(detect_button, Qt.MouseButton.LeftButton)
    assert "DETECTADO" in card._detect_result.text()


def test_prefill_from_usb_apple_device_fills_usb_fields(
    qtbot, tmp_storage: StorageManager
) -> None:
    """Un dispositivo USB real de Apple prellena vendor_id/product_id en la tarjeta."""
    view = _build_view(qtbot, VENDOR_LAB_SECTION, tmp_storage)

    apple_card = None
    for index in range(view._plugins_list.count()):
        if "Apple" in view._plugins_list.item(index).text():
            view._plugins_list.setCurrentRow(index)
            apple_card = view._detail_stack.currentWidget()
            break
    assert apple_card is not None

    apple_card.prefill_from_properties(
        {
            "ro.product.manufacturer": "Apple",
            "usb.vendor_id": "05ac",
            "usb.product_id": "12a8",
        }
    )
    assert apple_card._usb_edits["usb.vendor_id"].text() == "05ac"
    assert apple_card._usb_edits["usb.product_id"].text() == "12a8"
    # Tarjeta USB no rellena campos getprop (no existen en la tarjeta de Apple).
    assert "ro.product.manufacturer" not in apple_card._edits


# ------------------------------------------------------------------
# Pruebas de DeviceService: VID 05ac (Apple) se muestra en USB
# ------------------------------------------------------------------


def test_device_service_shows_usb_apple_device(
    tmp_storage: StorageManager, device_service: DeviceService, monkeypatch
) -> None:
    """Un dispositivo USB Apple (VID 05ac) se detecta con TRANSPORT_USB."""
    from openmobile.core.device import UsbDeviceInfo, UsbListing

    def fake_list_devices(include_serial=False):
        return UsbListing(
            devices=(
                UsbDeviceInfo(
                    vendor_id="05ac",
                    product_id="12a8",
                    manufacturer="Apple Inc.",
                    product="iPhone",
                    serial=None,
                    bus="1",
                    device_number="5",
                ),
            ),
            error=None,
        )

    monkeypatch.setattr(device_service._usb, "list_devices", fake_list_devices)
    snapshot = device_service.scan()
    usb_devices = [d for d in snapshot.devices if d.transport == "usb"]
    assert len(usb_devices) == 1
    assert usb_devices[0].vendor_id == "05ac"
    assert usb_devices[0].product_id == "12a8"
    assert usb_devices[0].manufacturer == "Apple Inc."


def test_device_service_is_not_android_vendor_for_05ac(tmp_storage: StorageManager):
    """is_android_vendor("05ac") es False (Apple no es Android)."""
    from openmobile.core.vendors import is_android_vendor

    assert is_android_vendor("05ac") is False
    assert is_android_vendor("04e8") is True  # Samsung sigue siendo Android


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

    pixel = PixelPlugin()
    motorola = MotorolaPlugin()

    # Al menos uno de los plugins debe devolver un booleano real (no se asume
    # qué fabricante está conectado).
    assert isinstance(pixel.detect(properties), bool)
    assert isinstance(motorola.detect(properties), bool)
