"""Vistas de las secciones de OpenMobile Suite (ETAPA 2)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QListWidget,
    QVBoxLayout,
    QWidget,
)

from openmobile import __version__
from openmobile.core.sections import SECTIONS, Section
from openmobile.core.storage import StorageManager
from openmobile.services.home_service import HomeService

_VOLUME_SECTIONS = frozenset({"firmware", "data", "electronics"})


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
            "Información básica: sin datos. La detección USB, ADB y Fastboot se "
            "incorpora en la etapa 3."
        )
        self.basic_info_label.setObjectName("MutedLabel")
        self.basic_info_label.setWordWrap(True)
        for widget in (
            self.manufacturer_label,
            self.model_label,
            self.connection_label,
            self.basic_info_label,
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
            self.device_label.setText("Dispositivo detectado")
        else:
            self.device_label.setText("Sin dispositivo conectado")
        self.manufacturer_label.setText(f"Fabricante: {snapshot.manufacturer or '—'}")
        self.model_label.setText(f"Modelo: {snapshot.model or '—'}")
        status = "Conectado" if snapshot.connection_status == "connected" else "Desconectado"
        self.connection_label.setText(f"Estado de conexión: {status}")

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
) -> QWidget:
    """Construye la vista correspondiente a una sección."""
    if section.key == "home":
        return HomeView(home_service)
    if section.key == "settings":
        return SettingsView(storage)
    return ModulePlaceholderView(
        title=section.title,
        subtitle=section.description,
        stage=section.stage,
        requires_volume=section.key in _VOLUME_SECTIONS,
        limited_mode=storage.limited_mode,
    )
