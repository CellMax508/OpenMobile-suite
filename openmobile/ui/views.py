"""Vistas de las secciones de OpenMobile Suite."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from openmobile import __version__
from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.device import (
    DetectedDevice,
    DeviceHistoryEntry,
    ToolStatus,
)
from openmobile.core.sections import SECTIONS, Section
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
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
    """Pantalla principal: estado real e historial."""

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

        modules_title = QLabel("Módulos de la suite")
        modules_title.setObjectName("MutedLabel")
        tools_layout.addWidget(modules_title)

        self.modules_list = QListWidget()
        self.modules_list.setObjectName("DataList")
        for section in SECTIONS[1:]:
            self.modules_list.addItem(section.title)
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
    """Sección aún no implementada: informa que está pendiente sin simular funciones."""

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

        state = QLabel("Módulo pendiente.")
        state.setObjectName("MutedLabel")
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
    """Configuración: rutas de almacenamiento, versión y plugins de fabricante (usuario)."""

    def __init__(
        self,
        storage: StorageManager,
        plugin_manager: PluginManager | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Configuración",
            "Rutas de almacenamiento, datos de la aplicación y plugins de fabricante.",
            parent,
        )
        self._storage = storage
        self._plugin_manager = plugin_manager or PluginManager()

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

        self._build_plugin_card()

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
        """Actualiza las rutas, el estado del almacenamiento y el listado de plugins."""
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

        self._reload_plugin_list()

    # ------------------------------------------------------------------
    # Tarjeta de plugins de fabricante (usuario)
    # ------------------------------------------------------------------

    def _build_plugin_card(self) -> None:
        card, layout = _card("Plugins de fabricante (usuario)")

        # Directorio de usuario y conteo.
        self._plugin_dir_label = QLabel()
        self._plugin_dir_label.setObjectName("MutedLabel")
        self._plugin_dir_label.setWordWrap(True)
        layout.addWidget(self._plugin_dir_label)

        self._plugin_count_label = QLabel()
        self._plugin_count_label.setObjectName("ValueLabel")
        layout.addWidget(self._plugin_count_label)

        # Lista de plugins con origen y estado/error.
        self._plugin_list = QListWidget()
        self._plugin_list.setObjectName("DataList")
        self._plugin_list.setMaximumHeight(160)
        layout.addWidget(self._plugin_list)

        # Mensaje de error (no modales).
        self._plugin_error_label = QLabel()
        self._plugin_error_label.setObjectName("MutedLabel")
        self._plugin_error_label.setWordWrap(True)
        self._plugin_error_label.setStyleSheet("color: #ffb3b3;")
        self._plugin_error_label.setVisible(False)
        layout.addWidget(self._plugin_error_label)

        # Botones de gestión.
        buttons_layout = QGridLayout()
        buttons_layout.setSpacing(6)

        self._install_button = QPushButton("Instalar plugin...")
        self._install_button.setObjectName("PrimaryButton")
        self._install_button.clicked.connect(self._on_install_plugin)
        buttons_layout.addWidget(self._install_button, 0, 0)

        self._remove_button = QPushButton("Eliminar plugin de usuario")
        self._remove_button.clicked.connect(self._on_remove_plugin)
        buttons_layout.addWidget(self._remove_button, 0, 1)

        self._reload_button = QPushButton("Recargar")
        self._reload_button.clicked.connect(self._on_reload_plugins)
        buttons_layout.addWidget(self._reload_button, 1, 0)

        self._template_button = QPushButton("Crear plantilla de ejemplo")
        self._template_button.clicked.connect(self._on_create_template)
        buttons_layout.addWidget(self._template_button, 1, 1)

        self._open_folder_button = QPushButton("Abrir carpeta")
        self._open_folder_button.clicked.connect(self._on_open_folder)
        buttons_layout.addWidget(self._open_folder_button, 2, 0)

        layout.addLayout(buttons_layout)
        self.content.addWidget(card)

    def _reload_plugin_list(self) -> None:
        self._plugin_list.clear()
        self._plugin_dir_label.setText(f"Directorio de plugins: {self._plugin_manager.user_dir}")

        internal = self._plugin_manager.builtin_plugins()
        user = self._plugin_manager.user_plugins()
        self._plugin_count_label.setText(
            f"Cargados: {len(internal)} internos · {len(user)} de usuario"
        )

        details = self._plugin_manager.plugin_details()
        for info in details:
            origin_tag = "interno" if info.origin == "built-in" else "usuario"
            self._plugin_list.addItem(
                f"{info.display_name} ({info.plugin_id}) · {origin_tag}"
            )

        # Errores de plugins de usuario (si los hay).
        errors = self._plugin_manager.errors
        if errors:
            self._plugin_error_label.setVisible(True)
            self._plugin_error_label.setText("Errores de carga: " + " · ".join(errors))
        else:
            self._plugin_error_label.setVisible(False)

    def _show_plugin_error(self, message: str) -> None:
        self._plugin_error_label.setVisible(True)
        self._plugin_error_label.setText(message)

    def _hide_plugin_error(self) -> None:
        self._plugin_error_label.setVisible(False)

    def _on_install_plugin(self) -> None:

        self._hide_plugin_error()
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar plugin de fabricante",
            str(self._plugin_manager.user_dir.parent),
            "Plugins de fabricante (*.py);;Todos los archivos (*)",
        )
        if not path:
            return
        self._plugin_manager.install(path)
        errors = self._plugin_manager.errors
        if errors:
            self._show_plugin_error("Error al instalar: " + errors[-1])
        else:
            self._hide_plugin_error()
            self._reload_plugin_list()
            self._notify_plugins_changed()

    def _on_remove_plugin(self) -> None:
        self._hide_plugin_error()
        current = self._plugin_list.currentItem()
        if current is None:
            self._show_plugin_error("Selecciona un plugin de usuario para eliminar.")
            return
        text = current.text()
        # Extraer plugin_id del item "Nombre (id) · origen"
        try:
            plugin_id = text.split("(")[1].split(")")[0]
        except IndexError:
            self._show_plugin_error("No se pudo identificar el plugin seleccionado.")
            return
        self._plugin_manager.remove(plugin_id)
        errors = self._plugin_manager.errors
        if errors:
            self._show_plugin_error("Error al eliminar: " + errors[-1])
        else:
            self._hide_plugin_error()
            self._reload_plugin_list()
            self._notify_plugins_changed()

    def _on_reload_plugins(self) -> None:
        self._hide_plugin_error()
        self._plugin_manager.reload()
        errors = self._plugin_manager.errors
        if errors:
            self._show_plugin_error("Error al recargar: " + " · ".join(errors))
        else:
            self._hide_plugin_error()
        self._reload_plugin_list()
        self._notify_plugins_changed()

    def _on_create_template(self) -> None:

        self._hide_plugin_error()
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar plantilla de plugin de ejemplo",
            str(self._plugin_manager.user_dir / "example_vendor.py"),
            "Python (*.py)",
        )
        if not path:
            return
        try:
            self._plugin_manager.create_example_template(path)
        except OSError:
            self._show_plugin_error(f"No se pudo escribir la plantilla en {path}.")
            return
        self._hide_plugin_error()
        self._reload_plugin_list()
        self._notify_plugins_changed()

    def _on_open_folder(self) -> None:

        folder = self._plugin_manager.user_dir
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            self._show_plugin_error(f"No se pudo crear la carpeta {folder}.")
            return
        url = QUrl.fromLocalFile(str(folder))
        QDesktopServices.openUrl(url)

    def _notify_plugins_changed(self) -> None:
        """Notifica a las vistas que dependen de los plugins (Inicio y VendorLabView)."""
        self._plugin_manager.plugins_changed.emit()


def build_section_view(
    section: Section,
    home_service: HomeService,
    storage: StorageManager,
    device_service: DeviceService | None = None,
    plugin_manager: PluginManager | None = None,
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
        from openmobile.services.android_tools_service import AndroidToolsService
        from openmobile.services.audit_service import AuditService
        from openmobile.ui.android_tools_view import AndroidToolsView

        db_tools: SQLiteAdapter = home_service.audit.db
        tools_service = AndroidToolsService(storage, AuditService(db_tools))
        return AndroidToolsView(tools_service, storage, device_service)

    if section.key == "vendor_lab":
        from openmobile.ui.vendor_lab_view import VendorLabView

        return VendorLabView(section, home_service, storage, plugin_manager=plugin_manager)
    if section.key == "electronics":
        from openmobile.services.audit_service import AuditService
        from openmobile.services.electronics_service import ElectronicsService
        from openmobile.ui.electronics_view import ElectronicsView

        db_electronics: SQLiteAdapter = home_service.audit.db
        service = ElectronicsService(storage, db_electronics, AuditService(db_electronics))
        return ElectronicsView(service, storage)
    if section.key == "service":
        from openmobile.services.audit_service import AuditService
        from openmobile.services.service_center_service import ServiceCenterService
        from openmobile.ui.service_center_view import ServiceCenterView

        db_service: SQLiteAdapter = home_service.audit.db
        service_center = ServiceCenterService(storage, db_service, AuditService(db_service))
        return ServiceCenterView(service_center, storage)
    if section.key == "recuperacion":
        from openmobile.adapters.recovery import (
            AdbRecoveryBackend,
            DownloadRecoveryBackend,
            EdlRecoveryBackend,
            FastbootRecoveryBackend,
            IosRecoveryBackend,
        )
        from openmobile.services.audit_service import AuditService
        from openmobile.services.recovery_service import RecoveryService
        from openmobile.ui.recovery_view import RecoveryView

        if device_service is None:
            raise ValueError("La sección Recuperación requiere un DeviceService")
        db_recovery: SQLiteAdapter = home_service.audit.db
        audit_recovery = AuditService(db_recovery)
        adb_recovery = AdbRecoveryBackend()
        fastboot_recovery = FastbootRecoveryBackend()
        edl_recovery = EdlRecoveryBackend()
        download_recovery = DownloadRecoveryBackend()
        ios_recovery = IosRecoveryBackend()
        recovery = RecoveryService(
            device_service=device_service,
            audit=audit_recovery,
            adb=adb_recovery,
            fastboot=fastboot_recovery,
            edl=edl_recovery,
            download=download_recovery,
            ios=ios_recovery,
        )
        return RecoveryView(device_service, storage, audit_recovery, recovery)
    if section.key == "settings":
        return SettingsView(storage, plugin_manager=plugin_manager)
    return ModulePlaceholderView(
        title=section.title,
        subtitle=section.description,
        stage=section.stage,
        requires_volume=section.key in _VOLUME_SECTIONS,
        limited_mode=storage.limited_mode,
    )
