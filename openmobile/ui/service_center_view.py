"""Vista de la sección Servicio técnico (ETAPA 9).

Pestañas: Clientes, Equipos, Órdenes, Repuestos.

- Clientes: tabla con nombre/documento/teléfono; Agregar, Editar, Eliminar con
  QInputDialog y confirmación al borrar.
- Equipos: lista con cliente, marca, modelo, serial y estado; alta/edición con
  combo de estado y selector de cliente.
- Órdenes: lista con cliente/equipo/estado/total; detalle con ítems (tabla),
  alta de repuesto/mano de obra con cantidad y precio, cambio de estado,
  eliminación con confirmación, y botones "Exportar CSV" y "Exportar PDF"
  (QFileDialog a export_dir; PDF con QPdfWriter + QTextDocument).
- Repuestos: tabla con stock y mínimo; resaltar filas con quantity <= min_stock;
  alta/edición/eliminación.

Errores reales con QMessageBox (no simular éxito); estados vacíos visibles.
Modo limitado: QLabel objectName="LimitedWarning" visible, botones de exportar
deshabilitados, resto de la UI usable porque la DB está en NVMe.
"""

from __future__ import annotations

from pathlib import Path
from typing import TypedDict

from PySide6.QtCore import QMarginsF, Qt
from PySide6.QtGui import QColor, QPageLayout, QPageSize, QPdfWriter, QTextDocument
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from openmobile.core.storage import StorageManager
from openmobile.services.service_center_service import (
    Client,
    Equipment,
    ServiceCenterService,
    SparePart,
    WorkOrderItem,
)
from openmobile.ui.views import SectionView, _card

_VALID_ORDER_STATUSES = (
    "abierta",
    "en_proceso",
    "pausada",
    "terminada",
    "facturada",
    "cancelada",
)

_VALID_EQUIPMENT_STATUSES = (
    "recibido",
    "en_proceso",
    "esperando_repuesto",
    "terminado",
    "entregado",
    "dado_de_baja",
)


class _ClientValues(TypedDict):
    name: str
    document: str | None
    phone: str | None
    email: str | None
    notes: str | None


class _EquipmentValues(TypedDict):
    client_id: int | None
    brand: str
    model: str
    serial: str | None
    problem: str | None
    status: str


class _WorkOrderItemValues(TypedDict):
    kind: str
    description: str
    quantity: str
    unit_price: str


class _SparePartValues(TypedDict):
    name: str
    code: str | None
    quantity: str
    min_stock: str
    unit_price: str
    notes: str | None


def _money(value: float) -> str:
    return f"${value:,.2f}"


def _set_cell(table: QTableWidget, row: int, column: int, text: str) -> None:
    item = QTableWidgetItem(text)
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    table.setItem(row, column, item)


class _ClientDialog(QDialog):
    """Diálogo simple para agregar/editar un cliente."""

    def __init__(
        self,
        parent: QWidget | None = None,
        client: Client | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Cliente" if client is None else "Editar cliente")
        self._client = client

        layout = QVBoxLayout(self)


        self._name_edit = QLineEdit(client.name if client is not None else "")
        self._name_edit.setPlaceholderText("Nombre")
        self._document_edit = QLineEdit(client.document if client is not None else "")
        self._document_edit.setPlaceholderText("Documento")
        self._phone_edit = QLineEdit(client.phone if client is not None else "")
        self._phone_edit.setPlaceholderText("Teléfono")
        self._email_edit = QLineEdit(client.email if client is not None else "")
        self._email_edit.setPlaceholderText("Email")
        self._notes_edit = QLineEdit(client.notes if client is not None else "")
        self._notes_edit.setPlaceholderText("Notas")

        form = QFormLayout()
        form.addRow("Nombre *:", self._name_edit)
        form.addRow("Documento:", self._document_edit)
        form.addRow("Teléfono:", self._phone_edit)
        form.addRow("Email:", self._email_edit)
        form.addRow("Notas:", self._notes_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> _ClientValues:
        return {
            "name": self._name_edit.text().strip(),
            "document": self._document_edit.text().strip() or None,
            "phone": self._phone_edit.text().strip() or None,
            "email": self._email_edit.text().strip() or None,
            "notes": self._notes_edit.text().strip() or None,
        }


class _EquipmentDialog(QDialog):
    """Diálogo simple para agregar/editar un equipo."""

    def __init__(
        self,
        parent: QWidget | None = None,
        equipment: Equipment | None = None,
        clients: tuple[Client, ...] = (),
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Equipo" if equipment is None else "Editar equipo")
        self._equipment = equipment


        layout = QVBoxLayout(self)
        form = QFormLayout()

        self._client_combo = QComboBox()
        for client in clients:
            self._client_combo.addItem(client.name, client.id)
        if equipment and equipment.client_id is not None:
            for index in range(self._client_combo.count()):
                if self._client_combo.itemData(index) == equipment.client_id:
                    self._client_combo.setCurrentIndex(index)
                    break

        self._brand_edit = QLineEdit(equipment.brand if equipment else "")
        self._brand_edit.setPlaceholderText("Marca")
        self._model_edit = QLineEdit(equipment.model if equipment else "")
        self._model_edit.setPlaceholderText("Modelo")
        self._serial_edit = QLineEdit((equipment.serial or "") if equipment else "")
        self._serial_edit.setPlaceholderText("Serial")
        self._problem_edit = QLineEdit((equipment.problem or "") if equipment else "")
        self._problem_edit.setPlaceholderText("Problema reportado")
        self._status_combo = QComboBox()
        self._status_combo.addItems(_VALID_EQUIPMENT_STATUSES)
        if equipment:
            self._status_combo.setCurrentText(equipment.status)

        form.addRow("Cliente:", self._client_combo)
        form.addRow("Marca *:", self._brand_edit)
        form.addRow("Modelo *:", self._model_edit)
        form.addRow("Serial:", self._serial_edit)
        form.addRow("Problema:", self._problem_edit)
        form.addRow("Estado:", self._status_combo)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> _EquipmentValues:
        client_id = self._client_combo.currentData()
        return {
            "client_id": int(client_id) if client_id is not None else None,
            "brand": self._brand_edit.text().strip(),
            "model": self._model_edit.text().strip(),
            "serial": self._serial_edit.text().strip() or None,
            "problem": self._problem_edit.text().strip() or None,
            "status": self._status_combo.currentText(),
        }


class _WorkOrderItemDialog(QDialog):
    """Diálogo para agregar/editar un ítem de orden de trabajo."""

    def __init__(
        self,
        parent: QWidget | None = None,
        item: WorkOrderItem | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Ítem de orden" if item is None else "Editar ítem")


        layout = QVBoxLayout(self)
        form = QFormLayout()

        self._kind_combo = QComboBox()
        self._kind_combo.addItems(("repuesto", "mano_obra", "otro"))
        if item:
            self._kind_combo.setCurrentText(item.kind)

        self._description_edit = QLineEdit(item.description if item else "")
        self._description_edit.setPlaceholderText("Descripción")
        self._quantity_edit = QLineEdit(str(item.quantity) if item else "1")
        self._quantity_edit.setPlaceholderText("Cantidad")
        self._price_edit = QLineEdit(f"{item.unit_price:.2f}" if item else "0.00")
        self._price_edit.setPlaceholderText("Precio unitario")

        form.addRow("Tipo:", self._kind_combo)
        form.addRow("Descripción *:", self._description_edit)
        form.addRow("Cantidad *:", self._quantity_edit)
        form.addRow("Precio unitario *:", self._price_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> _WorkOrderItemValues:
        return _WorkOrderItemValues(
            kind=self._kind_combo.currentText(),
            description=self._description_edit.text().strip(),
            quantity=self._quantity_edit.text().strip(),
            unit_price=self._price_edit.text().strip(),
        )


class _SparePartDialog(QDialog):
    """Diálogo para agregar/editar un repuesto."""

    def __init__(
        self,
        parent: QWidget | None = None,
        part: SparePart | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Repuesto" if part is None else "Editar repuesto")


        layout = QVBoxLayout(self)
        form = QFormLayout()

        self._name_edit = QLineEdit(part.name if part else "")
        self._name_edit.setPlaceholderText("Nombre")
        self._code_edit = QLineEdit((part.code or "") if part else "")
        self._code_edit.setPlaceholderText("Código")
        self._quantity_edit = QLineEdit(str(part.quantity) if part else "0")
        self._quantity_edit.setPlaceholderText("Cantidad en stock")
        self._min_stock_edit = QLineEdit(str(part.min_stock) if part else "0")
        self._min_stock_edit.setPlaceholderText("Stock mínimo")
        self._price_edit = QLineEdit(f"{part.unit_price:.2f}" if part else "0.00")
        self._price_edit.setPlaceholderText("Precio unitario")
        self._notes_edit = QLineEdit((part.notes or "") if part else "")
        self._notes_edit.setPlaceholderText("Notas")

        form.addRow("Nombre *:", self._name_edit)
        form.addRow("Código:", self._code_edit)
        form.addRow("Cantidad *:", self._quantity_edit)
        form.addRow("Stock mínimo *:", self._min_stock_edit)
        form.addRow("Precio unitario *:", self._price_edit)
        form.addRow("Notas:", self._notes_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> _SparePartValues:
        return _SparePartValues(
            name=self._name_edit.text().strip(),
            code=self._code_edit.text().strip() or None,
            quantity=self._quantity_edit.text().strip(),
            min_stock=self._min_stock_edit.text().strip(),
            unit_price=self._price_edit.text().strip(),
            notes=self._notes_edit.text().strip(),
        )


class ServiceCenterView(SectionView):
    """Sección Servicio técnico (ETAPA 9): clientes, equipos, órdenes, repuestos."""

    def __init__(
        self,
        service: ServiceCenterService,
        storage: StorageManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Servicio técnico",
            "Clientes, equipos, órdenes de trabajo, repuestos e informes PDF/CSV.",
            parent,
        )
        self._service = service
        self._storage = storage

        self._tabs = QTabWidget()
        self._tabs.setObjectName("ServiceTabs")

        self._clients_tab = self._build_clients_tab()
        self._equipment_tab = self._build_equipment_tab()
        self._orders_tab = self._build_orders_tab()
        self._parts_tab = self._build_parts_tab()

        self._tabs.addTab(self._clients_tab, "Clientes")
        self._tabs.addTab(self._equipment_tab, "Equipos")
        self._tabs.addTab(self._orders_tab, "Órdenes")
        self._tabs.addTab(self._parts_tab, "Repuestos")

        self.content.addWidget(self._tabs)

        # Advertencia de modo limitado (se muestra al final del contenido).
        self._limited_warning = QLabel(
            "Modo limitado: el HDD no está disponible. Las exportaciones a "
            "export_dir están deshabilitadas."
        )
        self._limited_warning.setObjectName("LimitedWarning")
        self._limited_warning.setStyleSheet("color: #ffb3b3; padding: 8px;")
        self._limited_warning.setWordWrap(True)
        self.content.addWidget(self._limited_warning)

        # Estado inicial
        self._refresh_clients()
        self._refresh_equipment()
        self._refresh_orders()
        self._refresh_parts()
        self._update_limited_mode_ui()

    # ------------------------------------------------------------------
    # Construcción de pestañas
    # ------------------------------------------------------------------

    def _build_clients_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        self._clients_table = QTableWidget(0, 5)
        self._clients_table.setHorizontalHeaderLabels(
            ["ID", "Nombre", "Documento", "Teléfono", "Email"]
        )
        self._clients_table.setObjectName("DataList")
        layout.addWidget(self._clients_table)

        self._clients_empty = QLabel("Sin clientes registrados.")
        self._clients_empty.setObjectName("MutedLabel")
        layout.addWidget(self._clients_empty)

        buttons = QHBoxLayout()
        self._add_client_button = QPushButton("Agregar cliente")
        self._add_client_button.clicked.connect(self._on_add_client)
        self._edit_client_button = QPushButton("Editar cliente")
        self._edit_client_button.clicked.connect(self._on_edit_client)
        self._delete_client_button = QPushButton("Eliminar cliente")
        self._delete_client_button.clicked.connect(self._on_delete_client)
        self._refresh_client_button = QPushButton("Refrescar")
        self._refresh_client_button.clicked.connect(self._refresh_clients)
        for button in (
            self._add_client_button,
            self._edit_client_button,
            self._delete_client_button,
            self._refresh_client_button,
        ):
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self._clients_table.itemSelectionChanged.connect(
            self._on_client_selection_changed
        )
        self._on_client_selection_changed()
        return widget

    def _build_equipment_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        self._equipment_table = QTableWidget(0, 7)
        self._equipment_table.setHorizontalHeaderLabels(
            ["ID", "Cliente", "Marca", "Modelo", "Serial", "Estado", "Problema"]
        )
        self._equipment_table.setObjectName("DataList")
        layout.addWidget(self._equipment_table)

        self._equipment_empty = QLabel("Sin equipos registrados.")
        self._equipment_empty.setObjectName("MutedLabel")
        layout.addWidget(self._equipment_empty)

        buttons = QHBoxLayout()
        self._add_equipment_button = QPushButton("Agregar equipo")
        self._add_equipment_button.clicked.connect(self._on_add_equipment)
        self._edit_equipment_button = QPushButton("Editar equipo")
        self._edit_equipment_button.clicked.connect(self._on_edit_equipment)
        self._delete_equipment_button = QPushButton("Eliminar equipo")
        self._delete_equipment_button.clicked.connect(self._on_delete_equipment)
        self._refresh_equipment_button = QPushButton("Refrescar")
        self._refresh_equipment_button.clicked.connect(self._refresh_equipment)
        for button in (
            self._add_equipment_button,
            self._edit_equipment_button,
            self._delete_equipment_button,
            self._refresh_equipment_button,
        ):
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self._equipment_table.itemSelectionChanged.connect(
            self._on_equipment_selection_changed
        )
        self._on_equipment_selection_changed()
        return widget

    def _build_orders_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # --- Lista de órdenes ---
        list_card, list_layout = _card("Órdenes de trabajo")
        self._orders_table = QTableWidget(0, 6)
        self._orders_table.setHorizontalHeaderLabels(
            ["ID", "Cliente", "Equipo", "Estado", "Total", "Resumen"]
        )
        self._orders_table.setObjectName("DataList")
        list_layout.addWidget(self._orders_table)

        self._orders_empty = QLabel("Sin órdenes de trabajo.")
        self._orders_empty.setObjectName("MutedLabel")
        list_layout.addWidget(self._orders_empty)

        order_buttons = QHBoxLayout()
        self._add_order_button = QPushButton("Agregar orden")
        self._add_order_button.clicked.connect(self._on_add_order)
        self._edit_order_button = QPushButton("Editar orden")
        self._edit_order_button.clicked.connect(self._on_edit_order)
        self._delete_order_button = QPushButton("Eliminar orden")
        self._delete_order_button.clicked.connect(self._on_delete_order)
        self._refresh_order_button = QPushButton("Refrescar")
        self._refresh_order_button.clicked.connect(self._refresh_orders)
        for button in (
            self._add_order_button,
            self._edit_order_button,
            self._delete_order_button,
            self._refresh_order_button,
        ):
            order_buttons.addWidget(button)
        order_buttons.addStretch(1)
        list_layout.addLayout(order_buttons)

        layout.addWidget(list_card)

        # --- Detalle de orden ---
        detail_card, detail_layout = _card("Detalle de orden")
        self._order_detail_label = QLabel("Seleccione una orden para ver el detalle.")
        self._order_detail_label.setObjectName("MutedLabel")
        detail_layout.addWidget(self._order_detail_label)

        self._order_items_table = QTableWidget(0, 5)
        self._order_items_table.setHorizontalHeaderLabels(
            ["ID", "Tipo", "Descripción", "Cantidad", "Subtotal"]
        )
        self._order_items_table.setObjectName("DataList")
        detail_layout.addWidget(self._order_items_table)

        self._order_items_empty = QLabel("Sin ítems.")
        self._order_items_empty.setObjectName("MutedLabel")
        detail_layout.addWidget(self._order_items_empty)

        item_buttons = QHBoxLayout()
        self._add_item_button = QPushButton("Agregar ítem")
        self._add_item_button.clicked.connect(self._on_add_order_item)
        self._edit_item_button = QPushButton("Editar ítem")
        self._edit_item_button.clicked.connect(self._on_edit_order_item)
        self._delete_item_button = QPushButton("Eliminar ítem")
        self._delete_item_button.clicked.connect(self._on_delete_order_item)
        self._refresh_items_button = QPushButton("Refrescar ítems")
        self._refresh_items_button.clicked.connect(self._refresh_order_detail)
        for button in (
            self._add_item_button,
            self._edit_item_button,
            self._delete_item_button,
            self._refresh_items_button,
        ):
            item_buttons.addWidget(button)
        item_buttons.addStretch(1)
        detail_layout.addLayout(item_buttons)

        # Cambio de estado
        status_layout = QHBoxLayout()
        self._order_status_combo = QComboBox()
        self._order_status_combo.addItems(_VALID_ORDER_STATUSES)
        self._change_status_button = QPushButton("Cambiar estado")
        self._change_status_button.clicked.connect(self._on_change_order_status)
        status_layout.addWidget(QLabel("Nuevo estado:"))
        status_layout.addWidget(self._order_status_combo)
        status_layout.addWidget(self._change_status_button)
        status_layout.addStretch(1)
        detail_layout.addLayout(status_layout)

        # Exportación
        export_card, export_layout = _card("Exportar orden")
        self._export_csv_button = QPushButton("Exportar CSV")
        self._export_csv_button.clicked.connect(self._on_export_csv)
        self._export_pdf_button = QPushButton("Exportar PDF")
        self._export_pdf_button.clicked.connect(self._on_export_pdf)
        export_layout.addWidget(self._export_csv_button)
        export_layout.addWidget(self._export_pdf_button)
        detail_layout.addWidget(export_card)

        self._orders_table.itemSelectionChanged.connect(
            self._on_order_selection_changed
        )
        self._on_order_selection_changed()

        detail_layout.addStretch(1)
        layout.addWidget(detail_card)

        return widget

    def _build_parts_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        self._parts_table = QTableWidget(0, 7)
        self._parts_table.setHorizontalHeaderLabels(
            ["ID", "Nombre", "Código", "Cantidad", "Stock mínimo", "Precio unitario", "Estado"]
        )
        self._parts_table.setObjectName("DataList")
        layout.addWidget(self._parts_table)

        self._parts_empty = QLabel("Sin repuestos registrados.")
        self._parts_empty.setObjectName("MutedLabel")
        layout.addWidget(self._parts_empty)

        buttons = QHBoxLayout()
        self._add_part_button = QPushButton("Agregar repuesto")
        self._add_part_button.clicked.connect(self._on_add_part)
        self._edit_part_button = QPushButton("Editar repuesto")
        self._edit_part_button.clicked.connect(self._on_edit_part)
        self._delete_part_button = QPushButton("Eliminar repuesto")
        self._delete_part_button.clicked.connect(self._on_delete_part)
        self._refresh_part_button = QPushButton("Refrescar")
        self._refresh_part_button.clicked.connect(self._refresh_parts)
        for button in (
            self._add_part_button,
            self._edit_part_button,
            self._delete_part_button,
            self._refresh_part_button,
        ):
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self._parts_table.itemSelectionChanged.connect(self._on_part_selection_changed)
        self._on_part_selection_changed()
        return widget

    # ------------------------------------------------------------------
    # Clientes
    # ------------------------------------------------------------------

    def _refresh_clients(self) -> None:
        clients = self._service.list_clients()
        self._clients_table.setRowCount(0)
        for client in clients:
            row = self._clients_table.rowCount()
            self._clients_table.insertRow(row)
            _set_cell(self._clients_table, row, 0, str(client.id))
            _set_cell(self._clients_table, row, 1, client.name)
            _set_cell(self._clients_table, row, 2, client.document or "")
            _set_cell(self._clients_table, row, 3, client.phone or "")
            _set_cell(self._clients_table, row, 4, client.email or "")
        has_clients = len(clients) > 0
        self._clients_table.setVisible(has_clients)
        self._clients_empty.setVisible(not has_clients)
        self._on_client_selection_changed()

    def _selected_client_id(self) -> int | None:
        row = self._clients_table.currentRow()
        if row < 0:
            return None
        item = self._clients_table.item(row, 0)
        return int(item.text()) if item is not None else None

    def _on_client_selection_changed(self) -> None:
        selected = self._selected_client_id() is not None
        self._edit_client_button.setEnabled(selected)
        self._delete_client_button.setEnabled(selected)

    def _on_add_client(self) -> None:
        dialog = _ClientDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        if not values["name"]:
            QMessageBox.warning(self, "Nombre requerido", "El nombre del cliente no puede estar vacío.")
            return
        try:
            self._service.create_client(
                name=values["name"],
                document=values["document"],
                phone=values["phone"],
                email=values["email"],
                notes=values["notes"],
            )
        except ValueError as e:
            QMessageBox.critical(self, "Error al crear cliente", str(e))
            return
        self._refresh_clients()

    def _on_edit_client(self) -> None:
        client_id = self._selected_client_id()
        if client_id is None:
            return
        client = self._service.get_client(client_id)
        if client is None:
            QMessageBox.warning(self, "Cliente no encontrado", "El cliente ya no existe.")
            self._refresh_clients()
            return
        dialog = _ClientDialog(self, client)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        if not values["name"]:
            QMessageBox.warning(self, "Nombre requerido", "El nombre del cliente no puede estar vacío.")
            return
        try:
            self._service.update_client(
                client_id,
                name=values["name"],
                document=values["document"],
                phone=values["phone"],
                email=values["email"],
                notes=values["notes"],
            )
        except ValueError as e:
            QMessageBox.critical(self, "Error al editar cliente", str(e))
            return
        self._refresh_clients()

    def _on_delete_client(self) -> None:
        client_id = self._selected_client_id()
        if client_id is None:
            return
        client = self._service.get_client(client_id)
        if client is None:
            QMessageBox.warning(self, "Cliente no encontrado", "El cliente ya no existe.")
            self._refresh_clients()
            return
        reply = QMessageBox.question(
            self,
            "Confirmar eliminación",
            f"¿Está seguro de que desea eliminar el cliente '{client.name}'?\n"
            "Sus equipos y órdenes quedarán con cliente sin asignar (SET NULL).",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.No:
            return
        try:
            self._service.delete_client(client_id)
        except ValueError as e:
            QMessageBox.critical(self, "Error al eliminar cliente", str(e))
            return
        self._refresh_clients()
        self._refresh_equipment()
        self._refresh_orders()

    # ------------------------------------------------------------------
    # Equipos
    # ------------------------------------------------------------------

    def _refresh_equipment(self) -> None:
        equipment = self._service.list_equipment()
        self._equipment_table.setRowCount(0)
        for eq in equipment:
            client = self._service.get_client(eq.client_id) if eq.client_id is not None else None
            client_name = client.name if client else "Sin cliente"
            row = self._equipment_table.rowCount()
            self._equipment_table.insertRow(row)
            _set_cell(self._equipment_table, row, 0, str(eq.id))
            _set_cell(self._equipment_table, row, 1, client_name)
            _set_cell(self._equipment_table, row, 2, eq.brand)
            _set_cell(self._equipment_table, row, 3, eq.model)
            _set_cell(self._equipment_table, row, 4, eq.serial or "")
            _set_cell(self._equipment_table, row, 5, eq.status)
            _set_cell(self._equipment_table, row, 6, eq.problem or "")
        has_equipment = len(equipment) > 0
        self._equipment_table.setVisible(has_equipment)
        self._equipment_empty.setVisible(not has_equipment)
        self._on_equipment_selection_changed()

    def _selected_equipment_id(self) -> int | None:
        row = self._equipment_table.currentRow()
        if row < 0:
            return None
        item = self._equipment_table.item(row, 0)
        return int(item.text()) if item is not None else None

    def _on_equipment_selection_changed(self) -> None:
        selected = self._selected_equipment_id() is not None
        self._edit_equipment_button.setEnabled(selected)
        self._delete_equipment_button.setEnabled(selected)

    def _on_add_equipment(self) -> None:
        clients = self._service.list_clients()
        dialog = _EquipmentDialog(self, clients=clients)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        try:
            self._service.create_equipment(
                client_id=values["client_id"],
                brand=values["brand"],
                model=values["model"],
                serial=values["serial"],
                problem=values["problem"],
                status=values["status"],
            )
        except ValueError as e:
            QMessageBox.critical(self, "Error al crear equipo", str(e))
            return
        self._refresh_equipment()

    def _on_edit_equipment(self) -> None:
        equipment_id = self._selected_equipment_id()
        if equipment_id is None:
            return
        equipment = self._service.get_equipment(equipment_id)
        if equipment is None:
            QMessageBox.warning(self, "Equipo no encontrado", "El equipo ya no existe.")
            self._refresh_equipment()
            return
        clients = self._service.list_clients()
        dialog = _EquipmentDialog(self, equipment, clients)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        try:
            self._service.update_equipment(
                equipment_id,
                client_id=values["client_id"],
                brand=values["brand"],
                model=values["model"],
                serial=values["serial"],
                problem=values["problem"],
                status=values["status"],
            )
        except ValueError as e:
            QMessageBox.critical(self, "Error al editar equipo", str(e))
            return
        self._refresh_equipment()

    def _on_delete_equipment(self) -> None:
        equipment_id = self._selected_equipment_id()
        if equipment_id is None:
            return
        equipment = self._service.get_equipment(equipment_id)
        if equipment is None:
            QMessageBox.warning(self, "Equipo no encontrado", "El equipo ya no existe.")
            self._refresh_equipment()
            return
        reply = QMessageBox.question(
            self,
            "Confirmar eliminación",
            f"¿Está seguro de que desea eliminar el equipo '{equipment.brand} {equipment.model}'?\n"
            "Las órdenes vinculadas quedarán con equipo sin asignar (SET NULL).",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.No:
            return
        try:
            self._service.delete_equipment(equipment_id)
        except ValueError as e:
            QMessageBox.critical(self, "Error al eliminar equipo", str(e))
            return
        self._refresh_equipment()
        self._refresh_orders()

    # ------------------------------------------------------------------
    # Órdenes
    # ------------------------------------------------------------------

    def _refresh_orders(self) -> None:
        orders = self._service.list_work_orders()
        self._orders_table.setRowCount(0)
        for order in orders:
            client = self._service.get_client(order.client_id) if order.client_id is not None else None
            equipment = self._service.get_equipment(order.equipment_id) if order.equipment_id is not None else None
            client_name = client.name if client else "Sin cliente"
            equipment_label = f"{equipment.brand} {equipment.model}" if equipment else "Sin equipo"
            detail = (
                self._service.get_work_order_detail(order.id)
                if order.id is not None
                else None
            )
            total = detail.total if detail else 0.0
            row = self._orders_table.rowCount()
            self._orders_table.insertRow(row)
            _set_cell(self._orders_table, row, 0, str(order.id))
            _set_cell(self._orders_table, row, 1, client_name)
            _set_cell(self._orders_table, row, 2, equipment_label)
            _set_cell(self._orders_table, row, 3, order.status)
            _set_cell(self._orders_table, row, 4, _money(total))
            _set_cell(self._orders_table, row, 5, order.summary)
        has_orders = len(orders) > 0
        self._orders_table.setVisible(has_orders)
        self._orders_empty.setVisible(not has_orders)
        self._on_order_selection_changed()

    def _selected_order_id(self) -> int | None:
        row = self._orders_table.currentRow()
        if row < 0:
            return None
        item = self._orders_table.item(row, 0)
        return int(item.text()) if item is not None else None

    def _on_order_selection_changed(self) -> None:
        selected = self._selected_order_id() is not None
        self._edit_order_button.setEnabled(selected)
        self._delete_order_button.setEnabled(selected)
        self._add_item_button.setEnabled(selected)
        self._change_status_button.setEnabled(selected)
        self._export_csv_button.setEnabled(selected and not self._storage.limited_mode)
        self._export_pdf_button.setEnabled(selected and not self._storage.limited_mode)
        if selected:
            self._refresh_order_detail()
        else:
            self._order_detail_label.setText("Seleccione una orden para ver el detalle.")
            self._order_items_table.setRowCount(0)
            self._order_items_empty.setVisible(True)

    def _refresh_order_detail(self) -> None:
        order_id = self._selected_order_id()
        if order_id is None:
            return
        detail = self._service.get_work_order_detail(order_id)
        if detail is None:
            self._order_detail_label.setText("Orden no encontrada.")
            self._order_items_table.setRowCount(0)
            self._order_items_empty.setVisible(True)
            return
        order = detail.order
        client = detail.client
        equipment = detail.equipment
        client_name = client.name if client else "Sin cliente"
        equipment_label = f"{equipment.brand} {equipment.model}" if equipment else "Sin equipo"
        self._order_detail_label.setText(
            f"Orden #{order.id} · {order.status} · Cliente: {client_name} · "
            f"Equipo: {equipment_label} · Total: {_money(detail.total)} · {order.summary}"
        )

        items = detail.items
        self._order_items_table.setRowCount(0)
        for item in items:
            row = self._order_items_table.rowCount()
            self._order_items_table.insertRow(row)
            _set_cell(self._order_items_table, row, 0, str(item.id))
            _set_cell(self._order_items_table, row, 1, item.kind)
            _set_cell(self._order_items_table, row, 2, item.description)
            _set_cell(self._order_items_table, row, 3, str(item.quantity))
            _set_cell(self._order_items_table, row, 4, _money(item.subtotal))
        has_items = len(items) > 0
        self._order_items_table.setVisible(has_items)
        self._order_items_empty.setVisible(not has_items)

    def _on_add_order(self) -> None:
        clients = self._service.list_clients()
        equipment = self._service.list_equipment()
        dialog = QDialog(self)
        dialog.setWindowTitle("Nueva orden de trabajo")

        layout = QVBoxLayout(dialog)
        form = QFormLayout()

        client_combo = QComboBox()
        client_combo.addItem("Sin cliente", None)
        for client in clients:
            client_combo.addItem(client.name, client.id)

        equipment_combo = QComboBox()
        equipment_combo.addItem("Sin equipo", None)
        for eq in equipment:
            eq_client = (
                self._service.get_client(eq.client_id) if eq.client_id is not None else None
            )
            label = f"{eq.brand} {eq.model} ({eq_client.name if eq_client else 'sin cliente'})"
            equipment_combo.addItem(label, eq.id)

        summary_edit = QLineEdit()
        summary_edit.setPlaceholderText("Resumen de la orden")

        status_combo = QComboBox()
        status_combo.addItems(_VALID_ORDER_STATUSES)

        form.addRow("Cliente:", client_combo)
        form.addRow("Equipo:", equipment_combo)
        form.addRow("Resumen *:", summary_edit)
        form.addRow("Estado:", status_combo)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        summary = summary_edit.text().strip()
        if not summary:
            QMessageBox.warning(self, "Resumen requerido", "El resumen de la orden no puede estar vacío.")
            return
        try:
            self._service.create_work_order(
                equipment_id=equipment_combo.currentData() if equipment_combo.currentData() is not None else None,
                client_id=client_combo.currentData() if client_combo.currentData() is not None else None,
                summary=summary,
                status=status_combo.currentText(),
            )
        except ValueError as e:
            QMessageBox.critical(self, "Error al crear orden", str(e))
            return
        self._refresh_orders()
        self._refresh_equipment()

    def _on_edit_order(self) -> None:
        order_id = self._selected_order_id()
        if order_id is None:
            return
        order = self._service.get_work_order(order_id)
        if order is None:
            QMessageBox.warning(self, "Orden no encontrada", "La orden ya no existe.")
            self._refresh_orders()
            return
        clients = self._service.list_clients()
        equipment = self._service.list_equipment()
        dialog = QDialog(self)
        dialog.setWindowTitle("Editar orden de trabajo")

        layout = QVBoxLayout(dialog)
        form = QFormLayout()

        client_combo = QComboBox()
        client_combo.addItem("Sin cliente", None)
        for client in clients:
            client_combo.addItem(client.name, client.id)
            if order.client_id is not None and client.id == order.client_id:
                client_combo.setCurrentIndex(client_combo.count() - 1)

        equipment_combo = QComboBox()
        equipment_combo.addItem("Sin equipo", None)
        for eq in equipment:
            eq_client = (
                self._service.get_client(eq.client_id) if eq.client_id is not None else None
            )
            label = f"{eq.brand} {eq.model} ({eq_client.name if eq_client else 'sin cliente'})"
            equipment_combo.addItem(label, eq.id)
            if order.equipment_id is not None and eq.id == order.equipment_id:
                equipment_combo.setCurrentIndex(equipment_combo.count() - 1)

        summary_edit = QLineEdit(order.summary)
        status_combo = QComboBox()
        status_combo.addItems(_VALID_ORDER_STATUSES)
        status_combo.setCurrentText(order.status)

        form.addRow("Cliente:", client_combo)
        form.addRow("Equipo:", equipment_combo)
        form.addRow("Resumen *:", summary_edit)
        form.addRow("Estado:", status_combo)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        summary = summary_edit.text().strip()
        if not summary:
            QMessageBox.warning(self, "Resumen requerido", "El resumen de la orden no puede estar vacío.")
            return
        try:
            self._service.update_work_order(
                order_id,
                equipment_id=equipment_combo.currentData() if equipment_combo.currentData() is not None else None,
                client_id=client_combo.currentData() if client_combo.currentData() is not None else None,
                summary=summary,
                status=status_combo.currentText(),
            )
        except ValueError as e:
            QMessageBox.critical(self, "Error al editar orden", str(e))
            return
        self._refresh_orders()
        self._refresh_order_detail()

    def _on_delete_order(self) -> None:
        order_id = self._selected_order_id()
        if order_id is None:
            return
        order = self._service.get_work_order(order_id)
        if order is None:
            QMessageBox.warning(self, "Orden no encontrada", "La orden ya no existe.")
            self._refresh_orders()
            return
        reply = QMessageBox.question(
            self,
            "Confirmar eliminación",
            f"¿Está seguro de que desea eliminar la orden #{order.id} '{order.summary}'?\n"
            "Sus ítems se eliminarán en cascada.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.No:
            return
        try:
            self._service.delete_work_order(order_id)
        except ValueError as e:
            QMessageBox.critical(self, "Error al eliminar orden", str(e))
            return
        self._refresh_orders()
        self._refresh_order_detail()

    def _on_add_order_item(self) -> None:
        order_id = self._selected_order_id()
        if order_id is None:
            return
        dialog = _WorkOrderItemDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        description = values["description"]
        if not description:
            QMessageBox.warning(self, "Descripción requerida", "La descripción del ítem no puede estar vacía.")
            return
        try:
            quantity = float(values["quantity"])
            unit_price = float(values["unit_price"])
        except ValueError:
            QMessageBox.critical(self, "Valores inválidos", "Cantidad y precio deben ser numéricos.")
            return
        try:
            self._service.add_work_order_item(
                work_order_id=order_id,
                kind=values["kind"],
                description=description,
                quantity=quantity,
                unit_price=unit_price,
            )
        except ValueError as e:
            QMessageBox.critical(self, "Error al agregar ítem", str(e))
            return
        self._refresh_order_detail()
        self._refresh_orders()

    def _on_edit_order_item(self) -> None:
        order_id = self._selected_order_id()
        if order_id is None:
            return
        row = self._order_items_table.currentRow()
        if row < 0:
            return
        item_id_item = self._order_items_table.item(row, 0)
        if item_id_item is None:
            return
        item_id = int(item_id_item.text())
        item = self._service.get_work_order_item(item_id)
        if item is None:
            QMessageBox.warning(self, "Ítem no encontrado", "El ítem ya no existe.")
            self._refresh_order_detail()
            return
        dialog = _WorkOrderItemDialog(self, item)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        description = values["description"]
        if not description:
            QMessageBox.warning(self, "Descripción requerida", "La descripción del ítem no puede estar vacía.")
            return
        try:
            quantity = float(values["quantity"])
            unit_price = float(values["unit_price"])
        except ValueError:
            QMessageBox.critical(self, "Valores inválidos", "Cantidad y precio deben ser numéricos.")
            return
        try:
            self._service.update_work_order_item(
                item_id,
                kind=values["kind"],
                description=description,
                quantity=quantity,
                unit_price=unit_price,
            )
        except ValueError as e:
            QMessageBox.critical(self, "Error al editar ítem", str(e))
            return
        self._refresh_order_detail()
        self._refresh_orders()

    def _on_delete_order_item(self) -> None:
        row = self._order_items_table.currentRow()
        if row < 0:
            return
        item_id_item = self._order_items_table.item(row, 0)
        if item_id_item is None:
            return
        item_id = int(item_id_item.text())
        item = self._service.get_work_order_item(item_id)
        if item is None:
            QMessageBox.warning(self, "Ítem no encontrado", "El ítem ya no existe.")
            self._refresh_order_detail()
            return
        reply = QMessageBox.question(
            self,
            "Confirmar eliminación",
            f"¿Está seguro de que desea eliminar el ítem '{item.description}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.No:
            return
        try:
            self._service.delete_work_order_item(item_id)
        except ValueError as e:
            QMessageBox.critical(self, "Error al eliminar ítem", str(e))
            return
        self._refresh_order_detail()
        self._refresh_orders()

    def _on_change_order_status(self) -> None:
        order_id = self._selected_order_id()
        if order_id is None:
            return
        order = self._service.get_work_order(order_id)
        if order is None:
            QMessageBox.warning(self, "Orden no encontrada", "La orden ya no existe.")
            self._refresh_orders()
            return
        new_status, ok = QInputDialog.getItem(
            self,
            "Cambiar estado",
            "Nuevo estado:",
            _VALID_ORDER_STATUSES,
            _VALID_ORDER_STATUSES.index(order.status),
            False,
        )
        if not ok:
            return
        try:
            self._service.update_work_order(order_id, status=new_status)
        except ValueError as e:
            QMessageBox.critical(self, "Error al cambiar estado", str(e))
            return
        self._refresh_orders()
        self._refresh_order_detail()

    # ------------------------------------------------------------------
    # Exportación
    # ------------------------------------------------------------------

    def _default_export_name(self, prefix: str, extension: str) -> str:
        from datetime import datetime

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{prefix}_{stamp}{extension}"

    def _on_export_csv(self) -> None:
        order_id = self._selected_order_id()
        if order_id is None:
            return
        detail = self._service.get_work_order_detail(order_id)
        if detail is None:
            QMessageBox.warning(self, "Orden no encontrada", "La orden ya no existe.")
            return
        if self._storage.limited_mode:
            QMessageBox.information(
                self,
                "Modo limitado",
                "No se pueden exportar informes en modo limitado.",
            )
            return
        default_name = self._default_export_name(f"orden_{order_id}", ".csv")
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar CSV",
            str(self._storage.paths.export_dir / default_name),
            "CSV (*.csv)",
        )
        if not selected:
            return
        try:
            content = self._service.build_order_report_csv(detail)
            Path(selected).write_text(content, encoding="utf-8")
        except (OSError, RuntimeError) as e:
            QMessageBox.critical(self, "Error al exportar CSV", str(e))
            return
        QMessageBox.information(self, "CSV exportado", f"Informe exportado a {selected}")

    def _on_export_pdf(self) -> None:
        order_id = self._selected_order_id()
        if order_id is None:
            return
        detail = self._service.get_work_order_detail(order_id)
        if detail is None:
            QMessageBox.warning(self, "Orden no encontrada", "La orden ya no existe.")
            return
        if self._storage.limited_mode:
            QMessageBox.information(
                self,
                "Modo limitado",
                "No se pueden exportar informes en modo limitado.",
            )
            return
        default_name = self._default_export_name(f"orden_{order_id}", ".pdf")
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar PDF",
            str(self._storage.paths.export_dir / default_name),
            "PDF (*.pdf)",
        )
        if not selected:
            return
        try:
            html = self._service.build_order_report_html(detail)
            self._write_pdf(html, selected)
        except (OSError, RuntimeError) as e:
            QMessageBox.critical(self, "Error al exportar PDF", str(e))
            return
        QMessageBox.information(self, "PDF exportado", f"Informe exportado a {selected}")

    def _write_pdf(self, html: str, path: str) -> None:
        """Escribe el HTML a PDF usando QPdfWriter (patrón de reports_view._export_to_pdf)."""
        printer = QPdfWriter(path)
        layout = printer.pageLayout()
        layout.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        layout.setOrientation(QPageLayout.Orientation.Portrait)
        layout.setMargins(QMarginsF(20, 20, 20, 20))
        printer.setPageLayout(layout)

        doc = QTextDocument()
        doc.setHtml(html)
        doc.print_(printer)

    # ------------------------------------------------------------------
    # Repuestos
    # ------------------------------------------------------------------

    def _refresh_parts(self) -> None:
        parts = self._service.list_spare_parts()
        self._parts_table.setRowCount(0)
        for part in parts:
            row = self._parts_table.rowCount()
            self._parts_table.insertRow(row)
            _set_cell(self._parts_table, row, 0, str(part.id))
            _set_cell(self._parts_table, row, 1, part.name)
            _set_cell(self._parts_table, row, 2, part.code or "")
            _set_cell(self._parts_table, row, 3, str(part.quantity))
            _set_cell(self._parts_table, row, 4, str(part.min_stock))
            _set_cell(self._parts_table, row, 5, _money(part.unit_price))
            low = part.low_stock
            status_text = "BAJO STOCK" if low else "OK"
            _set_cell(self._parts_table, row, 6, status_text)
            if low:
                for column in range(self._parts_table.columnCount()):
                    cell_item = self._parts_table.item(row, column)
                    if cell_item is not None:
                        cell_item.setBackground(QColor("#ffcccc"))
        has_parts = len(parts) > 0
        self._parts_table.setVisible(has_parts)
        self._parts_empty.setVisible(not has_parts)
        self._on_part_selection_changed()

    def _selected_part_id(self) -> int | None:
        row = self._parts_table.currentRow()
        if row < 0:
            return None
        item = self._parts_table.item(row, 0)
        return int(item.text()) if item is not None else None

    def _on_part_selection_changed(self) -> None:
        selected = self._selected_part_id() is not None
        self._edit_part_button.setEnabled(selected)
        self._delete_part_button.setEnabled(selected)

    def _on_add_part(self) -> None:
        dialog = _SparePartDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        name = values["name"]
        if not name:
            QMessageBox.warning(self, "Nombre requerido", "El nombre del repuesto no puede estar vacío.")
            return
        try:
            quantity = int(values["quantity"])
            min_stock = int(values["min_stock"])
            unit_price = float(values["unit_price"])
        except ValueError:
            QMessageBox.critical(self, "Valores inválidos", "Cantidad, stock mínimo y precio deben ser numéricos.")
            return
        try:
            self._service.create_spare_part(
                name=name,
                code=values["code"],
                quantity=quantity,
                min_stock=min_stock,
                unit_price=unit_price,
                notes=values["notes"],
            )
        except ValueError as e:
            QMessageBox.critical(self, "Error al crear repuesto", str(e))
            return
        self._refresh_parts()

    def _on_edit_part(self) -> None:
        part_id = self._selected_part_id()
        if part_id is None:
            return
        part = self._service.get_spare_part(part_id)
        if part is None:
            QMessageBox.warning(self, "Repuesto no encontrado", "El repuesto ya no existe.")
            self._refresh_parts()
            return
        dialog = _SparePartDialog(self, part)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        name = values["name"]
        if not name:
            QMessageBox.warning(self, "Nombre requerido", "El nombre del repuesto no puede estar vacío.")
            return
        try:
            quantity = int(values["quantity"])
            min_stock = int(values["min_stock"])
            unit_price = float(values["unit_price"])
        except ValueError:
            QMessageBox.critical(self, "Valores inválidos", "Cantidad, stock mínimo y precio deben ser numéricos.")
            return
        try:
            self._service.update_spare_part(
                part_id,
                name=name,
                code=values["code"],
                quantity=quantity,
                min_stock=min_stock,
                unit_price=unit_price,
                notes=values["notes"],
            )
        except ValueError as e:
            QMessageBox.critical(self, "Error al editar repuesto", str(e))
            return
        self._refresh_parts()

    def _on_delete_part(self) -> None:
        part_id = self._selected_part_id()
        if part_id is None:
            return
        part = self._service.get_spare_part(part_id)
        if part is None:
            QMessageBox.warning(self, "Repuesto no encontrado", "El repuesto ya no existe.")
            self._refresh_parts()
            return
        reply = QMessageBox.question(
            self,
            "Confirmar eliminación",
            f"¿Está seguro de que desea eliminar el repuesto '{part.name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.No:
            return
        try:
            self._service.delete_spare_part(part_id)
        except ValueError as e:
            QMessageBox.critical(self, "Error al eliminar repuesto", str(e))
            return
        self._refresh_parts()

    # ------------------------------------------------------------------
    # Modo limitado
    # ------------------------------------------------------------------

    def _update_limited_mode_ui(self) -> None:
        """Mostrar/ocultar advertencia de modo limitado y deshabilitar exportaciones."""
        if self._storage.limited_mode:
            self._limited_warning.setVisible(True)
            self._export_csv_button.setEnabled(False)
            self._export_pdf_button.setEnabled(False)
        else:
            self._limited_warning.setVisible(False)
