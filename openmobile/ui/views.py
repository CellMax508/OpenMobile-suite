"""Vistas de las secciones de OpenMobile Suite."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from openmobile import __version__
from openmobile.core.device import (
    DetectedDevice,
    DeviceHistoryEntry,
    ToolStatus,
)
from openmobile.core.sections import SECTIONS, Section
from openmobile.core.storage import StorageManager
from openmobile.services.device_service import DeviceService
from openmobile.services.home_service import HomeService

_VOLUME_SECTIONS = frozenset({"firmware", "data", "electronics"})


def _device_label(entry: DeviceHistoryEntry) -> str:
    """Etiqueta legible de una conexión histórica sin exponer seriales."""
    parts = [
        entry.model or entry.product or entry.manufacturer or entry.transport,
        entry.state,
    ]
    if entry.android_version:
        parts.append(f"Android {entry.android_version}")
    if entry.serial:
        parts.append(f"serial: {entry.serial}")
    return " · ".join(parts)


def _device_line(device: DetectedDevice, *, serial_authorized: bool) -> str:
    """Una línea de la lista de dispositivos detectados."""
    serial = device.serial if (serial_authorized and device.serial) else "oculto"
    parts = [
        device.label,
        device.transport,
        device.state,
        f"serial: {serial}",
    ]
    if device.vendor_id and device.product_id:
        parts.append(f"VID/PID: {device.vendor_id}:{device.product_id}")
    if device.android_version:
        parts.append(f"Android {device.android_version}")
    return " · ".join(parts)


def _tool_line(tool: ToolStatus) -> str:
    """Una línea del estado de las herramientas de detección."""
    if tool.available:
        return f"{tool.name}: disponible — {tool.detail}"
    return f"{tool.name}: no disponible — {tool.detail}"


def _card(title: str | None = None) -> tuple[QFrame, QVBoxLayout]:
    """Crea una tarjeta visual con layout vertical."""
    frame = QFrame()
    frame.setObjectName("Card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(8)
    if title:
        title_label = QLabel(title)
        title_label.setObjectName("CardTitle")
        layout.addWidget(title_label)
    return frame, layout


class SectionView(QWidget):
    """Vista base: título, subtítulo y área de contenido."""

    def __init__(self, title: str, subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)
        outer.setSpacing(6)

        title_label = QLabel(title)
        title_label.setObjectName("SectionTitle")
        outer.addWidget(title_label)

        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setObjectName("SectionSubtitle")
            subtitle_label.setWordWrap(True)
            outer.addWidget(subtitle_label)

        self.content = QVBoxLayout()
        self.content.setContentsMargins(0, 12, 0, 0)
        self.content.setSpacing(12)
        outer.addLayout(self.content, stretch=1)


class HomeView(SectionView):
    """Pantalla principal: estado real (vacío en ETAPA 2) e historial."""

    def __init__(self, service: HomeService, parent: QWidget | None = None) -> None:
        super().__init__(
            "Inicio",
            "Estado general de OpenMobile Suite. Los datos provienen de la base de "
            "datos y de los plugins cargados.",
            parent,
        )
        self._service = service

        grid = QGridLayout()
        grid.setSpacing(12)

        # --- Dispositivo conectado ---
        device_card, device_layout = _card("Dispositivo conectado")
        self.device_label = QLabel("Sin dispositivo conectado")
        self.device_label.setObjectName("ValueLabel")
        device_layout.addWidget(self.device_label)

        self.manufacturer_label = QLabel("Fabricante: —")
        self.model_label = QLabel("Modelo: —")
        self.connection_label = QLabel("Estado de conexión: Desconectado")
        self.basic_info_label = QLabel(
            "Información básica: sin datos. Se actualiza al detectar un dispositivo."
        )
        self.basic_info_label.setObjectName("MutedLabel")
        self.basic_info_label.setWordWrap(True)
        self.tools_label = QLabel()
        self.tools_label.setObjectName("MutedLabel")
        self.tools_label.setWordWrap(True)
        for widget in (
            self.manufacturer_label,
            self.model_label,
            self.connection_label,
            self.basic_info_label,
            self.tools_label,
        ):
            device_layout.addWidget(widget)
        device_layout.addStretch(1)
        grid.addWidget(device_card, 0, 0)

        # --- Herramientas disponibles ---
        tools_card, tools_layout = _card("Herramientas disponibles")
        self.plugins_label = QLabel("Plugins de fabricante cargados: 0")
        tools_layout.addWidget(self.plugins_label)

        modules_title = QLabel("Módulos de la suite (pendientes hasta su etapa)")
        modules_title.setObjectName("MutedLabel")
        tools_layout.addWidget(modules_title)

        self.modules_list = QListWidget()
        self.modules_list.setObjectName("DataList")
        for section in SECTIONS[1:]:
            self.modules_list.addItem(f"{section.title} · Etapa {section.stage}")
        self.modules_list.setMaximumHeight(220)
        tools_layout.addWidget(self.modules_list)
        grid.addWidget(tools_card, 0, 1)

        # --- Historial de operaciones ---
        history_card, history_layout = _card("Historial de operaciones")
        self.empty_history_label = QLabel("Sin operaciones registradas.")
        self.empty_history_label.setObjectName("MutedLabel")
        history_layout.addWidget(self.empty_history_label)
        self.operations_list = QListWidget()
        self.operations_list.setObjectName("DataList")
        self.operations_list.setMinimumHeight(140)
        history_layout.addWidget(self.operations_list)
        grid.addWidget(history_card, 1, 0, 1, 2)

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.content.addLayout(grid)
        self.content.addStretch(1)

        self.reload()

    def reload(self) -> None:
        """Actualiza la vista con un snapshot real del servicio."""
        snapshot = self._service.snapshot()
        if snapshot.device_connected:
            device = snapshot.devices[0]
            self.device_label.setText(device.label)
            self.basic_info_label.setText(
                f"Transporte: {device.transport} · Estado: {device.state} · "
                f"Serial: {device.serial if snapshot.serial_authorized and device.serial else 'oculto'}"
            )
        else:
            self.device_label.setText("Sin dispositivo conectado")
        self.manufacturer_label.setText(f"Fabricante: {snapshot.manufacturer or '—'}")
        self.model_label.setText(f"Modelo: {snapshot.model or '—'}")
        status = "Conectado" if snapshot.connection_status == "connected" else "Desconectado"
        self.connection_label.setText(f"Estado de conexión: {status}")

        self.tools_label.setText(
            "\n".join(_tool_line(tool) for tool in snapshot.tools)
            if snapshot.tools
            else "Herramientas: sin datos."
        )

        if snapshot.plugins:
            names = ", ".join(f"{p.display_name} ({p.plugin_id})" for p in snapshot.plugins)
            self.plugins_label.setText(
                f"Plugins de fabricante cargados: {len(snapshot.plugins)} — {names}"
            )
        else:
            self.plugins_label.setText("Plugins de fabricante cargados: 0")

        self.operations_list.clear()
        for entry in snapshot.operations:
            target = f" · {entry.target}" if entry.target else ""
            self.operations_list.addItem(
                f"{entry.timestamp} · {entry.action}{target} · {entry.result}"
            )
        has_ops = len(snapshot.operations) > 0
        self.operations_list.setVisible(has_ops)
        self.empty_history_label.setVisible(not has_ops)


class ModulePlaceholderView(SectionView):
    """Sección aún no implementada: informa su etapa sin simular funciones."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        stage: str,
        *,
        requires_volume: bool = False,
        limited_mode: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(title, subtitle, parent)
        card, layout = _card("Estado del módulo")

        state = QLabel(f"Pendiente — se implementa en la etapa {stage}.")
        state.setObjectName("StageBadge")
        layout.addWidget(state)

        detail = QLabel(
            "Esta sección todavía no tiene funcionalidad. No se muestran datos simulados."
        )
        detail.setObjectName("MutedLabel")
        detail.setWordWrap(True)
        layout.addWidget(detail)

        if requires_volume and limited_mode:
            warning = QLabel(
                "No disponible en modo limitado: el almacenamiento de volumen (HDD) "
                "no está montado."
            )
            warning.setObjectName("LimitedWarning")
            warning.setWordWrap(True)
            warning.setStyleSheet("color: #ffb3b3;")
            layout.addWidget(warning)

        self.content.addWidget(card)
        self.content.addStretch(1)


class DevicesView(SectionView):
    """Detección USB/ADB/Fastboot con historial y autorización de serial.

    La vista se alimenta exclusivamente con el ``DeviceService``. Si no hay
    dispositivo, muestra "Sin dispositivos"; nunca simula datos.
    """

    def __init__(
        self,
        service: DeviceService,
        storage: StorageManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Dispositivos",
            "Detección USB, ADB y Fastboot en tiempo real, identificación por "
            "getprop/VID-PID y historial de conexiones.",
            parent,
        )
        self._service = service
        self._storage = storage

        self._tool_label = QLabel()
        self._tool_label.setObjectName("MutedLabel")
        self._tool_label.setWordWrap(True)
        self.content.addWidget(self._tool_label)

        devices_card, devices_layout = _card("Dispositivos detectados")
        self._serial_checkbox = QCheckBox(
            "Mostrar y registrar el número de serie (persistente)"
        )
        devices_layout.addWidget(self._serial_checkbox)
        self._scan_button = QPushButton("Escanear ahora")
        devices_layout.addWidget(self._scan_button)
        self._devices_list = QListWidget()
        self._devices_list.setObjectName("DataList")
        devices_layout.addWidget(self._devices_list)
        self._devices_empty = QLabel("Sin dispositivos detectados.")
        self._devices_empty.setObjectName("MutedLabel")
        self._devices_empty.setWordWrap(True)
        devices_layout.addWidget(self._devices_empty)
        self.content.addWidget(devices_card)

        history_card, history_layout = _card("Historial de conexiones")
        self._history_list = QListWidget()
        self._history_list.setObjectName("DataList")
        self._history_list.setMinimumHeight(160)
        history_layout.addWidget(self._history_list)
        self._history_empty = QLabel("Sin conexiones registradas.")
        self._history_empty.setObjectName("MutedLabel")
        self._history_empty.setWordWrap(True)
        history_layout.addWidget(self._history_empty)
        self.content.addWidget(history_card)

        self._serial_checkbox.toggled.connect(self._on_serial_toggled)
        self._scan_button.clicked.connect(self._on_scan)

        self._serial_checkbox.setChecked(self._service.serial_authorized)
        self._reload()

    def reload(self) -> None:
        """Actualiza dispositivos, herramientas y historial con el estado real."""
        self._reload()

    def _on_scan(self) -> None:
        self._service.scan()
        self._reload()

    def _on_serial_toggled(self, enabled: bool) -> None:
        self._service.set_serial_authorized(enabled)
        self._reload()

    def _reload(self) -> None:
        snapshot = self._service.snapshot
        self._tool_label.setText(
            "\n".join(_tool_line(tool) for tool in snapshot.tools)
            if snapshot.tools
            else "Herramientas: sin datos."
        )

        self._devices_list.clear()
        for device in snapshot.devices:
            self._devices_list.addItem(_device_line(device, serial_authorized=snapshot.serial_authorized))
        has_devices = bool(snapshot.devices)
        self._devices_list.setVisible(has_devices)
        self._devices_empty.setVisible(not has_devices)

        entries = self._service.recent_connections()
        self._history_list.clear()
        for entry in entries:
            self._history_list.addItem(_device_label(entry))
        has_history = bool(entries)
        self._history_list.setVisible(has_history)
        self._history_empty.setVisible(not has_history)


class SettingsView(SectionView):
    """Configuración: rutas reales de almacenamiento y versión."""

    def __init__(self, storage: StorageManager, parent: QWidget | None = None) -> None:
        super().__init__(
            "Configuración",
            "Rutas de almacenamiento y datos de la aplicación.",
            parent,
        )
        self._storage = storage

        storage_card, storage_layout = _card("Almacenamiento híbrido (NVMe / HDD)")
        self.storage_state_label = QLabel()
        self.storage_state_label.setObjectName("ValueLabel")
        storage_layout.addWidget(self.storage_state_label)

        self.paths_label = QLabel()
        self.paths_label.setObjectName("MutedLabel")
        self.paths_label.setWordWrap(True)
        self.paths_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        storage_layout.addWidget(self.paths_label)
        self.content.addWidget(storage_card)

        about_card, about_layout = _card("Acerca de")
        version = QLabel(f"OpenMobile Suite {__version__} · Licencia GPL-3.0-only")
        about_layout.addWidget(version)

        description = QLabel(
            "Aplicación de escritorio para diagnóstico, firmware, datos y servicio "
            "técnico de dispositivos Android. Corre sobre Debian 13 x86_64; los "
            "dispositivos administrados son Android."
        )
        description.setObjectName("MutedLabel")
        description.setWordWrap(True)
        about_layout.addWidget(description)
        self.content.addWidget(about_card)

        self.content.addStretch(1)
        self.refresh()

    def refresh(self) -> None:
        """Actualiza las rutas y el estado del almacenamiento."""
        if self._storage.limited_mode:
            self.storage_state_label.setText("Modo limitado (HDD no disponible)")
        else:
            self.storage_state_label.setText("Modo normal (HDD disponible)")

        paths = self._storage.paths
        lines = [
            f"Data root (HDD): {paths.data_root}",
            f"Base SQLite (NVMe): {paths.db_path}",
            f"Caché (NVMe): {paths.cache_dir}",
            f"Staging (NVMe): {paths.staging_dir}",
            f"Firmware (HDD): {paths.firmware_dir}",
            f"Backups (HDD): {paths.backup_dir}",
            f"Adjuntos (HDD): {paths.attachments_dir}",
            f"Informes (HDD): {paths.export_dir}",
            f"Log (NVMe): {paths.log_path}",
        ]
        self.paths_label.setText("\n".join(lines))


def build_section_view(
    section: Section,
    home_service: HomeService,
    storage: StorageManager,
    device_service: DeviceService | None = None,
) -> QWidget:
    """Construye la vista correspondiente a una sección."""
    if section.key == "home":
        return HomeView(home_service)
    if section.key == "devices":
        if device_service is None:
            raise ValueError("La sección Dispositivos requiere un DeviceService")
        return DevicesView(device_service, storage)
    if section.key == "diagnostics" or section.key == "reports":
        from openmobile.ui.reports_view import ReportsView
        return ReportsView(home_service, storage, device_service)
    if section.key == "firmware":
        from openmobile.adapters.fastboot_adapter import FastbootAdapter
        from openmobile.adapters.sqlite_adapter import SQLiteAdapter
        from openmobile.core.firmware.catalog import FirmwareCatalog
        from openmobile.services.audit_service import AuditService
        from openmobile.services.flashing_service import FlashingService
        from openmobile.ui.firmware_view import FirmwareView

        # Reutilizar DB de home_service para consistencia
        db: SQLiteAdapter = home_service.audit.db
        catalog = FirmwareCatalog(storage, db)
        audit = AuditService(db)
        fastboot = FastbootAdapter()
        flashing = FlashingService(fastboot, audit)
        return FirmwareView(catalog, storage, flashing)
    if section.key == "data":
        from openmobile.adapters.sqlite_adapter import SQLiteAdapter
        from openmobile.services.audit_service import AuditService
        from openmobile.services.data_service import DataService
        from openmobile.ui.data_admin_view import DataAdminView

        db_data: SQLiteAdapter = home_service.audit.db
        audit_data = AuditService(db_data)
        if device_service is None:
            raise ValueError("La sección Administrador de datos requiere un DeviceService")
        data_service = DataService(storage, db_data, audit_data, device_service)
        return DataAdminView(data_service, storage, device_service)
    if section.key == "android_tools":
        from openmobile.adapters.sqlite_adapter import SQLiteAdapter
        from openmobile.services.android_tools_service import AndroidToolsService
        from openmobile.services.audit_service import AuditService
        from openmobile.ui.android_tools_view import AndroidToolsView

        db_tools: SQLiteAdapter = home_service.audit.db
        tools_service = AndroidToolsService(storage, AuditService(db_tools))
        return AndroidToolsView(tools_service, storage, device_service)

    if section.key == "vendor_lab":
        from openmobile.ui.vendor_lab_view import VendorLabView

        return VendorLabView(section, home_service, storage)
    if section.key == "electronics":
        from openmobile.adapters.sqlite_adapter import SQLiteAdapter
        from openmobile.services.audit_service import AuditService
        from openmobile.services.electronics_service import ElectronicsService
        from openmobile.ui.electronics_view import ElectronicsView

        db_electronics: SQLiteAdapter = home_service.audit.db
        service = ElectronicsService(storage, db_electronics, AuditService(db_electronics))
        return ElectronicsView(service, storage)
    if section.key == "service":
        from openmobile.adapters.sqlite_adapter import SQLiteAdapter
        from openmobile.services.audit_service import AuditService
        from openmobile.services.service_center_service import ServiceCenterService
        from openmobile.ui.service_center_view import ServiceCenterView

        db_service: SQLiteAdapter = home_service.audit.db
        service_center = ServiceCenterService(storage, db_service, AuditService(db_service))
        return ServiceCenterView(service_center, storage)
    if section.key == "settings":
        return SettingsView(storage)
    return ModulePlaceholderView(
        title=section.title,
        subtitle=section.description,
        stage=section.stage,
        requires_volume=section.key in _VOLUME_SECTIONS,
        limited_mode=storage.limited_mode,
    )
