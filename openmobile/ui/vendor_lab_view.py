"""Vista del Laboratorio multimarca (ETAPA 7).

Lista los plugins de fabricante cargados, muestra sus metadatos y capacidades,
permite probar la detección con las propiedades del dispositivo conectado o con
propiedades ingresadas manualmente, y muestra las fuentes oficiales de firmware
y notas del fabricante.

En modo limitado (sin HDD) muestra un aviso ``QLabel`` con
``objectName="LimitedWarning"`` y deshabilita las acciones que requieren volumen.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from openmobile.core.device import DetectedDevice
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
        value_edit = QTextEdit(value)
        value_edit.setObjectName("PropertyValue")
        value_edit.setFixedHeight(24)
        value_edit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(key_label, 0, 0)
        layout.addWidget(value_edit, 0, 1)
        layout.setColumnStretch(1, 1)
        self._key = key
        self._value = value_edit

    @property
    def key(self) -> str:
        return self._key

    @property
    def value(self) -> QTextEdit:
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
        self._edits: dict[str, QTextEdit] = {}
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

        # --- Detección con propiedades ---
        detect_card, detect_layout = _card("Probar detección (propiedades getprop)")
        for prop in _DETECT_PROPS:
            default = metadata.vendors[0] if prop == "ro.product.manufacturer" and metadata.vendors else ""
            row = PropertyRow(prop, default)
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

        # Acciones que requieren volumen: deshabilitadas en modo limitado.
        self._detect_button.setEnabled(not limited_mode)
        self._sources_list.setEnabled(not limited_mode)
        self._notices_edit.setEnabled(not limited_mode)
        self._partition_edit.setEnabled(not limited_mode)

    @property
    def plugin(self) -> VendorPlugin:
        return self._plugin

    def properties(self) -> dict[str, str]:
        result: dict[str, str] = {}
        for prop, edit in self._edits.items():
            value = edit.toPlainText().strip()
            if value:
                result[prop] = value
        return result

    def run_detection(self) -> None:
        detected = self._plugin.detect(self.properties())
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
        """Rellena las ediciones de propiedad vacías con valores reales del dispositivo."""
        for prop, value in properties.items():
            edit = self._edits.get(prop)
            if edit is not None and not edit.toPlainText().strip():
                edit.setPlainText(value)


class VendorLabView(SectionView):
    """Sección 'Laboratorio multimarca' (clave vendor_lab)."""

    def __init__(
        self,
        section: Section,
        home_service: HomeService,
        storage: StorageManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(section.title, section.description, parent)
        self._section = section
        self._home_service = home_service
        self._storage = storage
        self._plugin_manager = PluginManager()
        self._plugin_manager.discover()
        self._cards: list[PluginCard] = []

        # --- Lista de plugins ---
        plugins_card, plugins_layout = _card("Plugins de fabricante cargados")
        self._plugins_list = QListWidget()
        self._plugins_list.setObjectName("DataList")
        self._plugins_list.setMaximumHeight(140)
        self._plugins_list.currentRowChanged.connect(self._on_plugin_selected)
        plugins_layout.addWidget(self._plugins_list)
        self.content.addWidget(plugins_card)

        # --- Área de detalle (scroll) ---
        self._detail_area = QScrollArea()
        self._detail_area.setWidgetResizable(True)
        self._detail_area.setObjectName("DetailArea")
        self._detail_container = QWidget()
        self._detail_layout = QVBoxLayout(self._detail_container)
        self._detail_layout.setContentsMargins(0, 0, 0, 0)
        self._detail_layout.setSpacing(12)
        self._detail_layout.addStretch(1)
        self._detail_area.setWidget(self._detail_container)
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

        # Si hay dispositivo conectado, prellenar propiedades del plugin seleccionado.
        try:
            snapshot = home_service.snapshot()
        except Exception:  # pragma: no cover - defensivo en entornos sin dispositivos
            snapshot = None
        if snapshot is not None and snapshot.devices:
            self._prefill_from_device(snapshot.devices[0])

    # ------------------------------------------------------------------
    # Carga de plugins
    # ------------------------------------------------------------------

    def _reload_plugins(self) -> None:
        self._plugins_list.clear()
        self._cards = []
        for plugin in self._plugin_manager.plugins:
            card = PluginCard(plugin, limited_mode=self._storage.limited_mode)
            self._cards.append(card)
            self._plugins_list.addItem(
                f"{plugin.metadata.display_name} ({plugin.metadata.plugin_id})"
            )
        if self._plugins_list.count() > 0:
            self._plugins_list.setCurrentRow(0)

    def _on_plugin_selected(self, index: int) -> None:
        if index < 0 or index >= len(self._cards):
            return
        card = self._cards[index]

        # Limpiar detalle previo.
        while self._detail_layout.count():
            item = self._detail_layout.takeAt(0)
            if item is not None:
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()

        self._detail_layout.insertWidget(0, card)

    # ------------------------------------------------------------------
    # Prefill from real device
    # ------------------------------------------------------------------

    def _prefill_from_device(self, device: DetectedDevice) -> None:
        """Rellena las propiedades de detección con los datos reales del dispositivo."""
        properties: dict[str, str] = {}
        if device.manufacturer:
            properties["ro.product.manufacturer"] = device.manufacturer
        if device.model:
            properties["ro.product.model"] = device.model
        if device.product:
            properties["ro.product.device"] = device.product
        if device.android_version:
            properties["ro.build.version.release"] = device.android_version
        if not properties or not self._cards:
            return
        # Solo prellenar la tarjeta seleccionada actualmente (primera por defecto).
        self._cards[0].prefill_from_properties(properties)
