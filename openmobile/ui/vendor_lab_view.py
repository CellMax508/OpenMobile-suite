"""Vista del Laboratorio multimarca (ETAPA 7).

Lista los plugins de fabricante cargados, muestra sus metadatos y capacidades,
permite probar la detección con las propiedades del dispositivo conectado o con
propiedades ingresadas manualmente, y muestra las fuentes oficiales de firmware
y notas del fabricante.

En modo limitado (sin HDD) muestra un aviso ``QLabel`` con
``objectName="LimitedWarning"``. La detección en memoria (propiedades
getprop editables) no requiere volumen y permanece habilitada.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from openmobile.core.device import DetectedDevice, DeviceSnapshot
from openmobile.core.plugin import VendorPlugin
from openmobile.core.sections import Section
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
from openmobile.services.home_service import HomeService
from openmobile.ui.views import SectionView, _card

_DETECT_PROPS = (
    "ro.product.manufacturer",
    "ro.product.model",
    "ro.product.brand",
    "ro.product.device",
    "ro.build.version.release",
)


class PropertyRow(QWidget):
    """Una fila clave-valor de propiedades getprop."""

    def __init__(self, key: str, value: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        key_label = QLabel(key)
        key_label.setObjectName("MutedLabel")
        value_edit = QLineEdit(value)
        value_edit.setObjectName("PropertyValue")
        layout.addWidget(key_label, 0, 0)
        layout.addWidget(value_edit, 0, 1)
        layout.setColumnStretch(1, 1)
        self._key = key
        self._value = value_edit

    @property
    def key(self) -> str:
        return self._key

    @property
    def value(self) -> QLineEdit:
        return self._value


class PluginCard(QFrame):
    """Tarjeta con el detalle de un plugin de fabricante."""

    def __init__(
        self,
        plugin: VendorPlugin,
        *,
        limited_mode: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._plugin = plugin
        metadata = plugin.metadata
        self._limited_mode = limited_mode
        self._edits: dict[str, QLineEdit] = {}
        self._usb_edits: dict[str, QLineEdit] = {}
        # Campos que fueron rellenados automáticamente (no por el usuario).
        self._auto_filled: set[str] = set()
        self._auto_filled_usb: set[str] = set()
        self._detect_button: QPushButton | None = None
        self._detect_result: QLabel | None = None
        self.setObjectName("Card")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(10)

        title = QLabel(f"{metadata.display_name} ({metadata.plugin_id})")
        title.setObjectName("CardTitle")
        outer.addWidget(title)

        desc = QLabel(metadata.description or "Sin descripción.")
        desc.setObjectName("MutedLabel")
        desc.setWordWrap(True)
        outer.addWidget(desc)

        vendors = QLabel(f"Fabricantes: {', '.join(metadata.vendors) or '—'}")
        vendors.setObjectName("MutedLabel")
        vendors.setWordWrap(True)
        outer.addWidget(vendors)

        caps = QLabel(f"Capacidades: {', '.join(metadata.capabilities) or '—'}")
        caps.setObjectName("MutedLabel")
        caps.setWordWrap(True)
        outer.addWidget(caps)

        # --- Detección con propiedades getprop (solo si el plugin tiene "detect") ---
        capabilities = set(metadata.capabilities)
        self._has_getprop_detection = "detect" in capabilities
        self._has_usb_detection = "detect_usb" in capabilities

        if self._has_getprop_detection:
            detect_card, detect_layout = _card("Probar detección (propiedades getprop)")
            for prop in _DETECT_PROPS:
                row = PropertyRow(prop, "")
                self._edits[prop] = row.value
                detect_layout.addWidget(row)
            self._detect_button = QPushButton("¿Este plugin detecta este dispositivo?")
            self._detect_result = QLabel("")
            self._detect_result.setObjectName("MutedLabel")
            self._detect_result.setWordWrap(True)
            detect_layout.addWidget(self._detect_button)
            detect_layout.addWidget(self._detect_result)
            outer.addWidget(detect_card)
            self._detect_button.clicked.connect(self.run_detection)
        elif self._has_usb_detection:
            detect_card, detect_layout = _card("Probar detección (USB VID/PID)")
            note = QLabel(
                "El iPhone no expone propiedades getprop ni acepta ADB/fastboot. "
                "Detecta por Vendor ID USB de Apple (05ac), con o sin Product ID."
            )
            note.setObjectName("MutedLabel")
            note.setWordWrap(True)
            detect_layout.addWidget(note)
            vendor_row = PropertyRow("usb.vendor_id", "")
            product_row = PropertyRow("usb.product_id", "")
            combo_row = PropertyRow("usb.vendor_id:usb.product_id", "")
            self._usb_edits["usb.vendor_id"] = vendor_row.value
            self._usb_edits["usb.product_id"] = product_row.value
            self._usb_edits["usb.vendor_id:usb.product_id"] = combo_row.value
            detect_layout.addWidget(vendor_row)
            detect_layout.addWidget(product_row)
            detect_layout.addWidget(combo_row)
            self._detect_button = QPushButton("¿Este plugin detecta este dispositivo?")
            self._detect_result = QLabel("")
            self._detect_result.setObjectName("MutedLabel")
            self._detect_result.setWordWrap(True)
            detect_layout.addWidget(self._detect_button)
            detect_layout.addWidget(self._detect_result)
            outer.addWidget(detect_card)
            self._detect_button.clicked.connect(self.run_detection)
        else:
            self._detect_button = None
            self._detect_result = None

        # --- Fuentes de firmware ---
        sources_card, sources_layout = _card("Fuentes oficiales de firmware (consulta)")
        self._sources_list = QListWidget()
        self._sources_list.setObjectName("DataList")
        self._sources_list.setMaximumHeight(120)
        for source in plugin.firmware_sources:
            self._sources_list.addItem(f"{source.label} — {source.url}")
        sources_layout.addWidget(self._sources_list)
        outer.addWidget(sources_card)

        # --- Notas del fabricante ---
        notices_card, notices_layout = _card("Notas y avisos del fabricante")
        self._notices_edit = QTextEdit()
        self._notices_edit.setObjectName("NoticesEdit")
        self._notices_edit.setReadOnly(True)
        self._notices_edit.setMaximumHeight(100)
        self._notices_edit.setPlainText(
            "\n".join(f"• {n}" for n in plugin.manufacturer_notices)
            or "Sin notas del fabricante."
        )
        notices_layout.addWidget(self._notices_edit)
        outer.addWidget(notices_card)

        # --- Información de particiones/fastboot ---
        partition_card, partition_layout = _card("Particiones y modo fastboot (referencia)")
        self._partition_edit = QTextEdit()
        self._partition_edit.setObjectName("PartitionEdit")
        self._partition_edit.setReadOnly(True)
        self._partition_edit.setMaximumHeight(100)
        info = plugin.partition_info
        lines = [f"{key}: {value}" for key, value in info.items()]
        self._partition_edit.setPlainText("\n".join(lines) or "Sin información de particiones.")
        partition_layout.addWidget(self._partition_edit)
        outer.addWidget(partition_card)

        outer.addStretch(1)

        # La detección es en memoria y no requiere volumen: siempre habilitada.
        if self._detect_button is not None:
            self._detect_button.setEnabled(True)
        # Fuentes, notas y particiones son solo lectura de referencia.
        self._sources_list.setEnabled(True)
        self._notices_edit.setEnabled(True)
        self._partition_edit.setEnabled(True)

    @property
    def plugin(self) -> VendorPlugin:
        return self._plugin

    def properties(self) -> dict[str, str]:
        result: dict[str, str] = {}
        for prop, edit in self._edits.items():
            value = edit.text().strip()
            if value:
                result[prop] = value
        if self._has_usb_detection:
            for key, edit in self._usb_edits.items():
                value = edit.text().strip()
                if value:
                    result[key] = value
        return result

    def run_detection(self) -> None:
        detected = self._plugin.detect(self.properties())
        if self._detect_result is None:
            return
        if detected:
            self._detect_result.setText(
                f"DETECTADO: {self._plugin.metadata.display_name} aplica a este dispositivo."
            )
            self._detect_result.setStyleSheet("color: #9be7b4;")
        else:
            self._detect_result.setText(
                "No detectado: este plugin no coincide con las propiedades ingresadas."
            )
            self._detect_result.setStyleSheet("color: #ffb3b3;")

    def prefill_from_properties(self, properties: dict[str, str]) -> None:
        """Rellena propiedades automáticas y limpia las que ya no aplican.

        Los valores escritos a mano se respetan; solo se actualizan los campos
        que esta tarjeta rellenó previamente desde un dispositivo real.
        """
        for edits, auto_filled in (
            (self._edits, self._auto_filled),
            (self._usb_edits, self._auto_filled_usb),
        ):
            for prop in tuple(auto_filled):
                if prop not in properties:
                    edit = edits.get(prop)
                    if edit is not None:
                        edit.clear()
                    auto_filled.discard(prop)
            for prop, value in properties.items():
                edit = edits.get(prop)
                if edit is None:
                    continue
                if not edit.text().strip() or prop in auto_filled:
                    edit.setText(value)
                    auto_filled.add(prop)


class VendorLabView(SectionView):
    """Sección 'Laboratorio multimarca' (clave vendor_lab).

    Recibe el :class:`PluginManager` compartido (creado en ``openmobile/app.py``)
    en lugar de instanciar uno propio.
    """

    def __init__(
        self,
        section: Section,
        home_service: HomeService,
        storage: StorageManager,
        plugin_manager: PluginManager | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(section.title, section.description, parent)
        self._section = section
        self._home_service = home_service
        self._storage = storage
        self._plugin_manager = plugin_manager or PluginManager()
        self._plugin_manager.discover()
        self._cards: list[PluginCard] = []
        self._last_device_key: tuple | None = None

        # --- Lista de plugins ---
        plugins_card, plugins_layout = _card("Plugins de fabricante cargados")
        self._plugins_list = QListWidget()
        self._plugins_list.setObjectName("DataList")
        self._plugins_list.setMaximumHeight(140)
        self._plugins_list.currentRowChanged.connect(self._on_plugin_selected)
        plugins_layout.addWidget(self._plugins_list)
        self.content.addWidget(plugins_card)

        # --- Área de detalle (scroll + stack para evitar deleteLater de tarjetas) ---
        self._detail_area = QScrollArea()
        self._detail_area.setWidgetResizable(True)
        self._detail_area.setObjectName("DetailArea")
        self._detail_stack = QStackedWidget()
        self._detail_stack.setObjectName("DetailStack")
        self._detail_area.setWidget(self._detail_stack)
        self.content.addWidget(self._detail_area, stretch=1)

        # --- Advertencia de modo limitado ---
        self._limited_warning = QLabel(
            "Modo limitado: almacenamiento de volumen no disponible. "
            "Las acciones que requieren volumen están deshabilitadas."
        )
        self._limited_warning.setObjectName("LimitedWarning")
        self._limited_warning.setWordWrap(True)
        self._limited_warning.setStyleSheet("color: #ffb3b3;")
        self.content.addWidget(self._limited_warning)

        limited = storage.limited_mode
        self._limited_warning.setVisible(limited)

        self._reload_plugins()

        # Reaccionar a cambios de plugins (install/remove/reload desde SettingsView
        # o cualquier otro punto) para refrescar la lista sin recrear la vista.
        self._plugin_manager.plugins_changed.connect(self._reload_plugins)

        # Rellenar con el dispositivo actual y reaccionar al hotplug: la vista
        # puede construirse antes de conectar el teléfono.
        try:
            snapshot = home_service.snapshot()
        except Exception:  # pragma: no cover - defensivo en entornos sin dispositivos
            snapshot = None
        self._prefill_from_device(snapshot.devices[0] if snapshot and snapshot.devices else None)

        device_service = home_service.device_service
        if device_service is not None:
            device_service.devices_changed.connect(self._on_devices_changed)

    # ------------------------------------------------------------------
    # Carga de plugins
    # ------------------------------------------------------------------

    def _reload_plugins(self) -> None:
        self._plugins_list.clear()
        self._cards = []
        # Limpiar el stack de tarjetas previas (si se recarga).
        while self._detail_stack.count():
            item = self._detail_stack.widget(0)
            if item is not None:
                self._detail_stack.removeWidget(item)
        for plugin in self._plugin_manager.plugins:
            card = PluginCard(plugin, limited_mode=self._storage.limited_mode)
            self._cards.append(card)
            self._detail_stack.addWidget(card)
            self._plugins_list.addItem(
                f"{plugin.metadata.display_name} ({plugin.metadata.plugin_id})"
            )
        if self._plugins_list.count() > 0:
            self._plugins_list.setCurrentRow(0)

    def _on_plugin_selected(self, index: int) -> None:
        if index < 0 or index >= len(self._cards):
            return
        # QStackedWidget muestra/oculta tarjetas sin destruirlas: no hay deleteLater.
        self._detail_stack.setCurrentIndex(index)

    # ------------------------------------------------------------------
    # Prefill from real device
    # ------------------------------------------------------------------

    def _on_devices_changed(self, snapshot: DeviceSnapshot) -> None:
        """Actualiza las tarjetas cuando el servicio detecta cambios de dispositivo."""
        self._prefill_from_device(snapshot.devices[0] if snapshot.devices else None)

    def _prefill_from_device(self, device: DetectedDevice | None) -> None:
        """Rellena las propiedades de detección con los datos reales del dispositivo."""
        if device is None:
            key = None
            properties: dict[str, str] = {}
        else:
            key = (
                device.transport,
                device.serial,
                device.manufacturer,
                device.brand,
                device.model,
                device.product,
                device.device,
                device.android_version,
                device.vendor_id,
                device.product_id,
            )
            properties = {}
            if device.manufacturer:
                properties["ro.product.manufacturer"] = device.manufacturer
            if device.model:
                properties["ro.product.model"] = device.model
            if device.brand:
                properties["ro.product.brand"] = device.brand
            device_name = device.device or device.product
            if device_name:
                properties["ro.product.device"] = device_name
            if device.android_version:
                properties["ro.build.version.release"] = device.android_version
            if device.vendor_id:
                properties["usb.vendor_id"] = device.vendor_id
            if device.product_id:
                properties["usb.product_id"] = device.product_id

        # Evita sobrescribir los campos en cada escaneo si el dispositivo es el mismo.
        if key == self._last_device_key:
            return
        self._last_device_key = key
        if not self._cards:
            return
        # Cada tarjeta solo usa los campos que corresponde a su modo de detección:
        # tarjetas getprop ignoran los campos USB y la tarjeta USB ignora getprop.
        for card in self._cards:
            card.prefill_from_properties(properties)
