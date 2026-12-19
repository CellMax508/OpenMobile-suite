"""Vista de reportes técnicos para la sección de Diagnóstico/Reportes.

Muestra información de dispositivos detectados, estado de herramientas,
historial de conexiones y permite exportar reportes a HTML, JSON o texto plano.
No depende de QtWebEngine; todo el contenido se genera nativamente."""

from __future__ import annotations

import json as _json
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from openmobile.core.device import DeviceSnapshot
from openmobile.core.storage import StorageManager
from openmobile.reports import generate_device_report, generate_json_report
from openmobile.services.device_service import DeviceService
from openmobile.services.home_service import HomeService


class ReportsView(QWidget):
    """Vista de reportes técnicos: información de dispositivos y exportación."""

    def __init__(
        self,
        home_service: HomeService,
        storage: StorageManager,
        device_service: DeviceService | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._home_service = home_service
        self._storage = storage
        self._device_service = device_service

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)
        outer.setSpacing(12)

        # --- Cabecera ---
        header = QHBoxLayout()
        self.title_label = QLabel("Reportes Técnicos")
        self.title_label.setObjectName("SectionTitle")
        header.addWidget(self.title_label)

        # Botón de escaneo
        self.scan_button = QPushButton("Escanear ahora")
        self.scan_button.clicked.connect(self._on_scan)
        header.addWidget(self.scan_button)
        header.addStretch(1)
        outer.addLayout(header)

        # --- Snapshot actual ---
        self._scan_card, self._scan_layout = self._make_card("Estado Actual")
        self._snapshot_info = QLabel("No se ha realizado escaneo reciente.")
        self._snapshot_info.setObjectName("MutedLabel")
        self._scan_layout.addWidget(self._snapshot_info)
        outer.addWidget(self._scan_card)

        # --- Dispositivos detectados ---
        self._devices_card, self._devices_layout = self._make_card(
            "Dispositivos Detectados"
        )
        self._devices_list = QListWidget()
        self._devices_list.setObjectName("DataList")
        self._devices_empty = QLabel("No se detectaron dispositivos.")
        self._devices_empty.setObjectName("MutedLabel")
        self._devices_layout.addWidget(self._devices_list)
        self._devices_layout.addWidget(self._devices_empty)
        outer.addWidget(self._devices_card)

        # --- Herramientas ---
        self._tools_card, self._tools_layout = self._make_card("Estado de Herramientas")
        self._tools_list = QListWidget()
        self._tools_list.setObjectName("DataList")
        self._tools_empty = QLabel("Sin datos de herramientas.")
        self._tools_empty.setObjectName("MutedLabel")
        self._tools_layout.addWidget(self._tools_list)
        self._tools_layout.addWidget(self._tools_empty)
        outer.addWidget(self._tools_card)

        # --- Historial ---
        self._history_card, self._history_layout = self._make_card(
            "Historial de Conexiones"
        )
        self._history_list = QListWidget()
        self._history_list.setObjectName("DataList")
        self._history_list.setMinimumHeight(140)
        self._history_empty = QLabel("Sin conexiones registradas.")
        self._history_empty.setObjectName("MutedLabel")
        self._history_layout.addWidget(self._history_list)
        self._history_layout.addWidget(self._history_empty)
        outer.addWidget(self._history_card)

        # --- Exportación ---
        export_card, export_layout = self._make_card("Exportar Reporte")
        self._format_combo = QLabel("Formato:")
        export_layout.addWidget(self._format_combo)
        self._format_box = QLabel("HTML | JSON | PDF | Texto")
        export_layout.addWidget(self._format_box)
        self._export_button = QPushButton("Exportar...")
        self._export_button.clicked.connect(self._on_export)
        export_layout.addWidget(self._export_button)
        outer.addWidget(export_card)

        # --- Conectar señales ---
        if self._device_service:
            self._device_service.devices_changed.connect(self._on_devices_changed)

        # Cargar estado inicial
        self._reload()

    # ------------------------------------------------------------------
    # Helper: card
    # ------------------------------------------------------------------

    @staticmethod
    def _make_card(title: str | None = None) -> tuple[QFrame, QVBoxLayout]:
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

    # ------------------------------------------------------------------
    # Recarga
    # ------------------------------------------------------------------

    def _reload(self) -> None:
        """Carga el snapshot actual y actualiza todas las vistas."""
        snapshot = self._device_service.snapshot if self._device_service else None
        self._update_snapshot_info(snapshot)
        self._update_devices(snapshot)
        self._update_tools(snapshot)
        self._update_history()

    def _update_snapshot_info(self, snapshot: DeviceSnapshot | None) -> None:
        if snapshot is None:
            self._snapshot_info.setText("No hay servicio de dispositivos.")
        else:
            authorized = "Sí" if snapshot.serial_authorized else "No"
            devices_count = len(snapshot.devices)
            self._snapshot_info.setText(
                f"Serial autorizado: {authorized} · "
                f"Dispositivos: {devices_count} · "
                f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )

    def _update_devices(self, snapshot: DeviceSnapshot | None) -> None:
        self._devices_list.clear()
        if snapshot and snapshot.devices:
            for device in snapshot.devices:
                label = device.label
                transport = device.transport
                state = device.state
                serial = device.serial or "oculto"
                self._devices_list.addItem(
                    f"{label} · {transport} · {state} · serial: {serial}"
                )
            self._devices_list.setVisible(True)
            self._devices_empty.setVisible(False)
        else:
            self._devices_list.setVisible(False)
            self._devices_empty.setVisible(True)

    def _update_tools(self, snapshot: DeviceSnapshot | None) -> None:
        self._tools_list.clear()
        if snapshot and snapshot.tools:
            for tool in snapshot.tools:
                name = tool.name
                available = "✅ disponible" if tool.available else "❌ no disponible"
                detail = tool.detail
                self._tools_list.addItem(f"{name}: {available} · {detail}")
            self._tools_list.setVisible(True)
            self._tools_empty.setVisible(False)
        else:
            self._tools_list.setVisible(False)
            self._tools_empty.setVisible(True)

    def _update_history(self) -> None:
        self._history_list.clear()
        if self._device_service:
            entries = self._device_service.recent_connections(limit=20)
            if entries:
                for entry in entries:
                    connected = (
                        entry.connected_at[:16] if entry.connected_at else "N/A"
                    )
                    disconnected = (
                        entry.disconnected_at[:16] if entry.disconnected_at else "N/A"
                    )
                    transport = entry.transport
                    state = entry.state
                    serial = entry.serial or "N/A"
                    self._history_list.addItem(
                        f"{connected} → {disconnected} · {transport} · {state} · serial: {serial}"
                    )
                self._history_list.setVisible(True)
                self._history_empty.setVisible(False)
            else:
                self._history_list.setVisible(False)
                self._history_empty.setVisible(True)
        else:
            self._history_list.setVisible(False)
            self._history_empty.setVisible(True)

    # ------------------------------------------------------------------
    # Scan
    # ------------------------------------------------------------------

    def _on_scan(self) -> None:
        if self._device_service:
            self._device_service.scan()
        self._reload()

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------

    def _on_export(self) -> None:
        """Abre diálogo para exportar el reporte."""
        if not self._device_service:
            return

        snapshot = self._device_service.snapshot
        html_content = generate_device_report(snapshot, self._device_service.db)

        # Diálogo de guardar archivo
        default_name = f"reporte_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        _, ext = "html", ".html"
        paths: dict[str, str] = {
            "HTML": ".html",
            "JSON": ".json",
            "PDF": ".pdf",
            "Texto": ".txt",
        }

        # Usamos QFileDialog para seleccionar destino
        from PySide6.QtWidgets import QFileDialog as _FD

        selected, _ = _FD.getSaveFileName(
            self,
            "Exportar Reporte",
            f"{default_name}{ext}",
            ";;".join(
                f"{label} (*{ext})"
                for label, ext in paths.items()
            ),
        )
        if not selected:
            return

        # Determinar formato por extensión
        chosen_ext = Path(selected).suffix.lower()
        if chosen_ext == ".json":
            data = generate_json_report(snapshot, self._device_service.db)
            content = _json.dumps(data, indent=2, ensure_ascii=False)
        elif chosen_ext == ".pdf":
            self._export_to_pdf(html_content, selected)
            return
        elif chosen_ext == ".txt":
            # Reporte de texto simple
            content = self._simple_text_report(snapshot)
        else:
            content = html_content

        try:
            Path(selected).parent.mkdir(parents=True, exist_ok=True)
            with open(selected, "w", encoding="utf-8") as f:
                f.write(content)
            self._show_message(f"Reporte exportado a {selected}")
        except OSError as e:
            self._show_message(f"Error al exportar: {e}", error=True)

    def _export_to_pdf(self, html: str, path: str) -> None:
        """Exporta HTML a PDF usando QPdfWriter."""
        printer = QPdfWriter(path)
        layout = printer.pageLayout()
        layout.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        layout.setOrientation(QPageLayout.Orientation.Portrait)
        layout.setMargins(QMarginsF(20, 20, 20, 20))
        printer.setPageLayout(layout)

        doc = QTextDocument()
        doc.setHtml(html)
        doc.print_(printer)
        self._show_message(f"Reporte exportado a {path}")

    def _simple_text_report(self, snapshot: DeviceSnapshot) -> str:
        """Genera un reporte de texto plano simple."""
        lines: list[str] = []
        lines.append("Reporte Técnico OpenMobile Suite")
        lines.append(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"Serial autorizado: {'Sí' if snapshot.serial_authorized else 'No'}")
        lines.append("")
        lines.append("Dispositivos Detectados:")
        if snapshot.devices:
            for device in snapshot.devices:
                lines.append(f"  - {device.label} ({device.transport}, {device.state})")
        else:
            lines.append("  Ninguno")
        lines.append("")
        lines.append("Herramientas:")
        if snapshot.tools:
            for tool in snapshot.tools:
                avail = "disponible" if tool.available else "no disponible"
                lines.append(f"  - {tool.name}: {avail} ({tool.detail})")
        else:
            lines.append("  Ninguna")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Signals
    # ------------------------------------------------------------------

    def _on_devices_changed(self) -> None:
        """Reacciona a cambios en la detección de dispositivos."""
        self._reload()

    def _show_message(self, msg: str, error: bool = False) -> None:
        """Muestra un mensaje temporal (por ahora, solo log)."""
        import logging
        level = logging.ERROR if error else logging.INFO
        logger = logging.getLogger(__name__)
        logger.log(level, msg)
        # TODO: reemplazar con QMessageBox o status bar en futuro