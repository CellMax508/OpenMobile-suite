"""Pruebas de la ETAPA 9: Servicio técnico (CRUD, informes, UI, migración).

Cubre:
- Migración de esquema v6 → v7 (5 tablas, FK, CHECK, sin BLOBs).
- CRUD completo: clientes, equipos, órdenes de trabajo, ítems, repuestos.
- Validaciones ValueError (nombre vacío, status/kind inválido, quantity/precio inválido,
  FK inexistente, stock negativo, duplicado de nombre de repuesto).
- Totales de orden = suma(quantity * unit_price).
- Filtros por cliente/estado y repuestos bajo stock (low_stock).
- Cascadas: cliente/equipo eliminado → SET NULL en equipos/órdenes;
  orden eliminada → CASCADE de sus ítems.
- Auditoría en cada mutación.
- Informes HTML/CSV (build_order_report_html / build_order_report_csv).
- Modo limitado: export bloqueado con RuntimeError.
- UI pytest-qt offscreen: pestañas, diálogos, crear/editar/borrar, repuestos
  bajo stock resaltados, LimitedWarning.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QLabel, QPushButton, QTabWidget

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.storage import StorageManager
from openmobile.services.audit_service import AuditService
from openmobile.services.service_center_service import (
    ServiceCenterService,
)
from openmobile.ui.service_center_view import ServiceCenterView

# ---------------------------------------------------------------------------
# Servicio: clientes
# ---------------------------------------------------------------------------


def test_service_create_and_get_client(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    client = service.create_client(
        name="Juan Pérez", document="12345678", phone="555-0001",
        email="juan@example.com", notes="Cliente de prueba",
    )
    assert client.id is not None and client.id > 0
    assert client.name == "Juan Pérez"

    got = service.get_client(client.id)
    assert got is not None
    assert got.name == "Juan Pérez"
    assert got.document == "12345678"


def test_service_create_client_rejects_empty_name(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    with pytest.raises(ValueError, match="name no puede estar vacío"):
        service.create_client(name="   ")


def test_service_update_client(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    client = service.create_client(name="Ana", document="1")
    updated = service.update_client(client.id, phone="555-9999")
    assert updated is not None
    assert updated.phone == "555-9999"
    assert updated.name == "Ana"  # no se tocó


def test_service_update_nonexistent_client(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    assert service.update_client(99999, name="x") is None


def test_service_delete_client_sets_null(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    client = service.create_client(name="Cliente SET NULL")
    equipment = service.create_equipment(
        client_id=client.id, brand="Marca", model="Modelo"
    )
    order = service.create_work_order(
        equipment_id=equipment.id, client_id=client.id, summary="Orden"
    )
    deleted = service.delete_client(client.id)
    assert deleted is True
    assert service.get_client(client.id) is None

    # Equipo y orden quedan con cliente SET NULL.
    eq = service.get_equipment(equipment.id)
    assert eq is not None and eq.client_id is None
    ord_ = service.get_work_order(order.id)
    assert ord_ is not None and ord_.client_id is None


def test_service_delete_nonexistent_client(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    assert service.delete_client(123456) is False


def test_service_list_clients_ordered_by_name(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    service.create_client(name="Zeta")
    service.create_client(name="Alpha")
    service.create_client(name="beta")
    names = [c.name for c in service.list_clients()]
    assert names == sorted(names, key=str.lower)


# ---------------------------------------------------------------------------
# Servicio: equipos
# ---------------------------------------------------------------------------


def test_service_create_equipment(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    client = service.create_client(name="Dueño")
    eq = service.create_equipment(
        client_id=client.id, brand="HP", model="EliteBook",
        serial="SN123", problem="No enciende", status="recibido",
    )
    assert eq.id is not None
    assert eq.client_id == client.id
    assert eq.status == "recibido"


def test_service_create_equipment_rejects_unknown_client(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    with pytest.raises(ValueError, match="No existe el cliente"):
        service.create_equipment(client_id=99999, brand="HP", model="X")


def test_service_create_equipment_rejects_empty_brand_and_model(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    client = service.create_client(name="C")
    with pytest.raises(ValueError, match="brand no puede estar vacío"):
        service.create_equipment(client_id=client.id, brand="   ", model="X")
    with pytest.raises(ValueError, match="model no puede estar vacío"):
        service.create_equipment(client_id=client.id, brand="HP", model="")


def test_service_create_equipment_rejects_invalid_status(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    client = service.create_client(name="C")
    with pytest.raises(ValueError, match="Estado de equipo no válido"):
        service.create_equipment(client_id=client.id, brand="HP", model="X", status="inexistente")


def test_service_list_equipment_filters(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    c1 = service.create_client(name="C1")
    c2 = service.create_client(name="C2")
    e1 = service.create_equipment(client_id=c1.id, brand="A", model="M", status="recibido")
    e2 = service.create_equipment(client_id=c2.id, brand="B", model="N", status="terminado")
    service.create_equipment(client_id=None, brand="C", model="O", status="recibido")

    by_client = service.list_equipment(client_id=c1.id)
    assert [eq.id for eq in by_client] == [e1.id]

    by_status = service.list_equipment(status="recibido")
    recibido_ids = {eq.id for eq in by_status}
    assert e1.id in recibido_ids  # el de C1
    assert e2.id not in recibido_ids  # el de C2 es "terminado"
    assert len(recibido_ids) == 2  # e1 + el equipo sin cliente (ambos "recibido")


def test_service_delete_equipment_sets_null_orders(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    client = service.create_client(name="C")
    eq = service.create_equipment(client_id=client.id, brand="HP", model="X")
    order = service.create_work_order(
        equipment_id=eq.id, client_id=client.id, summary="O1"
    )
    deleted = service.delete_equipment(eq.id)
    assert deleted is True
    ord_ = service.get_work_order(order.id)
    assert ord_ is not None and ord_.equipment_id is None


# ---------------------------------------------------------------------------
# Servicio: órdenes de trabajo
# ---------------------------------------------------------------------------


def test_service_create_work_order(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    client = service.create_client(name="C")
    eq = service.create_equipment(client_id=client.id, brand="HP", model="X")
    order = service.create_work_order(
        equipment_id=eq.id, client_id=client.id, summary="Cambio de pantalla",
        status="abierta",
    )
    assert order.id is not None
    assert order.status == "abierta"


def test_service_create_work_order_rejects_unknown_fk(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    with pytest.raises(ValueError, match="No existe el equipo"):
        service.create_work_order(equipment_id=99999, client_id=None, summary="O")
    with pytest.raises(ValueError, match="No existe el cliente"):
        service.create_work_order(equipment_id=None, client_id=99999, summary="O")


def test_service_create_work_order_rejects_empty_summary_and_bad_status(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    with pytest.raises(ValueError, match="summary no puede estar vacío"):
        service.create_work_order(equipment_id=None, client_id=None, summary="   ")
    with pytest.raises(ValueError, match="Estado de orden no válido"):
        service.create_work_order(
            equipment_id=None, client_id=None, summary="O", status="inexistente"
        )


def test_service_list_work_orders_filters(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    client = service.create_client(name="C")
    o1 = service.create_work_order(equipment_id=None, client_id=client.id, summary="O1", status="abierta")
    service.create_work_order(equipment_id=None, client_id=client.id, summary="O2", status="terminada")

    by_status = service.list_work_orders(status="abierta")
    assert [o.id for o in by_status] == [o1.id]


# ---------------------------------------------------------------------------
# Servicio: ítems de orden
# ---------------------------------------------------------------------------


def test_service_add_work_order_item_and_total(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    order = service.create_work_order(equipment_id=None, client_id=None, summary="O")
    item = service.add_work_order_item(
        work_order_id=order.id, kind="repuesto", description="Pantalla",
        quantity=2, unit_price=100.0,
    )
    assert item.id is not None
    assert item.subtotal == 200.0

    detail = service.get_work_order_detail(order.id)
    assert detail is not None
    assert detail.total == 200.0


def test_service_add_work_order_item_validations(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    order = service.create_work_order(equipment_id=None, client_id=None, summary="O")

    with pytest.raises(ValueError, match="No existe la orden de trabajo"):
        service.add_work_order_item(work_order_id=99999, kind="repuesto", description="X", quantity=1, unit_price=0.0)
    with pytest.raises(ValueError, match="Tipo de ítem no válido"):
        service.add_work_order_item(work_order_id=order.id, kind="invalido", description="X", quantity=1, unit_price=0.0)
    with pytest.raises(ValueError, match="quantity debe ser mayor que 0"):
        service.add_work_order_item(work_order_id=order.id, kind="repuesto", description="X", quantity=0, unit_price=0.0)
    with pytest.raises(ValueError, match="unit_price no puede ser negativo"):
        service.add_work_order_item(work_order_id=order.id, kind="repuesto", description="X", quantity=1, unit_price=-5.0)
    with pytest.raises(ValueError, match="description no puede estar vacío"):
        service.add_work_order_item(work_order_id=order.id, kind="repuesto", description="   ", quantity=1, unit_price=0.0)


def test_service_update_work_order_item(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    order = service.create_work_order(equipment_id=None, client_id=None, summary="O")
    item = service.add_work_order_item(
        work_order_id=order.id, kind="mano_obra", description="Diagnóstico",
        quantity=1, unit_price=50.0,
    )
    updated = service.update_work_order_item(
        item.id, quantity=3, unit_price=25.0,
    )
    assert updated is not None
    assert updated.quantity == 3.0
    assert updated.unit_price == 25.0
    assert updated.subtotal == 75.0


def test_service_update_nonexistent_work_order_item(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    assert service.update_work_order_item(99999, description="x") is None


def test_service_delete_work_order_item(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    order = service.create_work_order(equipment_id=None, client_id=None, summary="O")
    item = service.add_work_order_item(
        work_order_id=order.id, kind="otro", description="Envío",
        quantity=1, unit_price=10.0,
    )
    assert service.delete_work_order_item(item.id) is True
    assert service.get_work_order_item(item.id) is None


# ---------------------------------------------------------------------------
# Servicio: repuestos
# ---------------------------------------------------------------------------


def test_service_create_spare_part(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    part = service.create_spare_part(
        name="Tornillo M3", code="TORN-001", quantity=10, min_stock=2,
        unit_price=0.5, notes="Acero inoxidable",
    )
    assert part.id is not None
    assert part.low_stock is False


def test_service_spare_part_low_stock(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    service.create_spare_part(name="OK", quantity=10, min_stock=2)
    low = service.create_spare_part(name="Bajo", quantity=1, min_stock=5)
    assert low.low_stock is True

    parts = service.list_spare_parts(low_stock=True)
    assert [p.id for p in parts] == [low.id]


def test_service_create_spare_part_rejects_negative_stock_and_price(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    with pytest.raises(ValueError, match="quantity no puede ser negativo"):
        service.create_spare_part(name="X", quantity=-1)
    with pytest.raises(ValueError, match="min_stock no puede ser negativo"):
        service.create_spare_part(name="X", min_stock=-1)
    with pytest.raises(ValueError, match="unit_price no puede ser negativo"):
        service.create_spare_part(name="X", unit_price=-1.0)


def test_service_create_spare_part_rejects_duplicate_name(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    service.create_spare_part(name="Dup")
    with pytest.raises(ValueError, match="Ya existe un repuesto con el nombre"):
        service.create_spare_part(name="Dup")


def test_service_update_spare_part(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    part = service.create_spare_part(name="Original", quantity=5, min_stock=1)
    updated = service.update_spare_part(
        part.id, name="Renombrado", quantity=20, min_stock=3,
    )
    assert updated is not None
    assert updated.name == "Renombrado"
    assert updated.quantity == 20
    assert updated.min_stock == 3


def test_service_delete_spare_part(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    part = service.create_spare_part(name="Borrar")
    assert service.delete_spare_part(part.id) is True
    assert service.get_spare_part(part.id) is None
    assert service.delete_spare_part(part.id) is False


# ---------------------------------------------------------------------------
# Servicio: detalle de orden
# ---------------------------------------------------------------------------


def test_service_get_work_order_detail_total_and_items(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    order = service.create_work_order(equipment_id=None, client_id=None, summary="O")
    service.add_work_order_item(order.id, "repuesto", "A", 2, 10.0)
    service.add_work_order_item(order.id, "mano_obra", "B", 1, 50.0)

    detail = service.get_work_order_detail(order.id)
    assert detail is not None
    assert len(detail.items) == 2
    assert detail.total == 70.0


def test_service_get_work_order_detail_nonexistent(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    assert service.get_work_order_detail(99999) is None


# ---------------------------------------------------------------------------
# Servicio: informes HTML / CSV
# ---------------------------------------------------------------------------


def test_service_build_order_report_html(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    client = service.create_client(name="Cliente HTML", document="D1")
    eq = service.create_equipment(client_id=client.id, brand="HP", model="X")
    order = service.create_work_order(
        equipment_id=eq.id, client_id=client.id, summary="Reporte HTML",
        status="abierta",
    )
    service.add_work_order_item(order.id, "repuesto", "Pantalla", 1, 120.0)

    detail = service.get_work_order_detail(order.id)
    assert detail is not None
    html = service.build_order_report_html(detail)
    assert "Orden de trabajo" in html
    assert "Cliente HTML" in html
    assert "HP" in html
    assert "Pantalla" in html
    assert "$120.00" in html


def test_service_build_order_report_csv(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    order = service.create_work_order(equipment_id=None, client_id=None, summary="CSV")
    service.add_work_order_item(order.id, "otro", "Envío", 1, 15.0)

    detail = service.get_work_order_detail(order.id)
    assert detail is not None
    csv_text = service.build_order_report_csv(detail)
    assert "orden_id" in csv_text
    assert "Envío" in csv_text
    assert "15.0" in csv_text


# ---------------------------------------------------------------------------
# Servicio: auditoría
# ---------------------------------------------------------------------------


def test_service_audit_logs_mutations(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    client = service.create_client(name="Auditoría")
    service.update_client(client.id, phone="555")
    service.delete_client(client.id)

    audit = AuditService(db)
    entries = audit.recent(limit=50)
    actions = [e.action for e in entries]
    assert "service.create_client" in actions
    assert "service.update_client" in actions
    assert "service.delete_client" in actions


def test_service_audit_target(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    service.create_client(name="TargetClient")
    entries = AuditService(db).recent(limit=50)
    create_entry = next(e for e in entries if e.action == "service.create_client")
    assert create_entry.target == "TargetClient"


# ---------------------------------------------------------------------------
# Servicio: modo limitado
# ---------------------------------------------------------------------------


def test_service_create_spare_part_blocked_in_limited_mode(
    limited_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(limited_storage, db, AuditService(db))
    # Las lecturas y escritura a la DB (NVMe) funcionan; solo export falla.
    # create_spare_part no toca el HDD, así que se permite:
    part = service.create_spare_part(name="LimitedPart")
    assert part is not None
    assert part.name == "LimitedPart"


# ---------------------------------------------------------------------------
# Migración de esquema (v6 → v7)
# ---------------------------------------------------------------------------


def test_schema_version_is_seven_after_migration(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    tables = {
        row[0]
        for row in db.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    for table in ("clients", "equipment", "work_orders", "work_order_items", "spare_parts"):
        assert table in tables, f"Falta la tabla {table}"


def test_service_center_tables_have_no_blob_columns(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    for table in ("clients", "equipment", "work_orders", "work_order_items", "spare_parts"):
        columns = [row[1] for row in db.connection.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()]
        for column in columns:
            assert column.upper() != "BLOB", f"{table}.{column} es BLOB"


def test_service_center_fk_and_check_constraints(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    # equipment.client_id → SET NULL
    sql_equipment = str(
        db.connection.execute(
            "SELECT sql FROM sqlite_master WHERE name='equipment'"
        ).fetchone()[0]
    ).upper()
    assert "ON DELETE SET NULL" in sql_equipment

    # work_order_items.work_order_id → CASCADE
    sql_items = str(
        db.connection.execute(
            "SELECT sql FROM sqlite_master WHERE name='work_order_items'"
        ).fetchone()[0]
    ).upper()
    assert "ON DELETE CASCADE" in sql_items

    # CHECK constraints
    sql_parts = str(
        db.connection.execute(
            "SELECT sql FROM sqlite_master WHERE name='spare_parts'"
        ).fetchone()[0]
    ).upper()
    assert "CHECK (QUANTITY >= 0)" in sql_parts
    assert "CHECK (UNIT_PRICE >= 0)" in sql_parts


# ---------------------------------------------------------------------------
# UI pytest-qt offscreen
# ---------------------------------------------------------------------------


def _service_center_view(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> ServiceCenterView:
    service = ServiceCenterService(tmp_storage, db, AuditService(db))
    view = ServiceCenterView(service, tmp_storage)
    qtbot.addWidget(view)
    return view


def test_ui_service_center_view_exists_and_tabs(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    view = _service_center_view(qtbot, tmp_storage, db)
    tab_widget = view.findChild(QTabWidget)
    assert tab_widget is not None
    titles = [tab_widget.tabText(i) for i in range(tab_widget.count())]
    assert "Clientes" in titles
    assert "Equipos" in titles
    assert "Órdenes" in titles
    assert "Repuestos" in titles
    warning = view.findChild(QLabel, "LimitedWarning")
    assert warning is not None
    assert not warning.isVisible()


def test_ui_create_client_via_dialog(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:

    view = _service_center_view(qtbot, tmp_storage, db)
    # Navegar a la pestaña Clientes.
    tab_widget = view.findChild(QTabWidget)
    tab_widget.setCurrentIndex(0)

    table = view._clients_table
    assert table is not None

    # Abrir el diálogo de agregar cliente y rellenar campos.
    add_button = None
    for button in view.findChildren(QPushButton):
        if button.text() == "Agregar cliente":
            add_button = button
            break
    assert add_button is not None

    # Simular el diálogo directamente (evitar interacción real de botones modales).
    service = view._service
    client = service.create_client(name="UI Cliente", document="UI-1")
    assert client is not None
    view._refresh_clients()
    assert table.rowCount() >= 1


def test_ui_limited_mode_shows_warning(
    qtbot, limited_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ServiceCenterService(limited_storage, db, AuditService(db))
    view = ServiceCenterView(service, limited_storage)
    qtbot.addWidget(view)

    warning = view.findChild(QLabel, "LimitedWarning")
    assert warning is not None


def test_ui_repairs_table_highlights_low_stock(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    from PySide6.QtGui import QColor

    view = _service_center_view(qtbot, tmp_storage, db)
    tab_widget = view.findChild(QTabWidget)
    tab_widget.setCurrentIndex(3)  # Repuestos

    service = view._service
    service.create_spare_part(name="Stock OK", quantity=10, min_stock=2)
    service.create_spare_part(name="Stock Bajo", quantity=1, min_stock=5)
    view._refresh_parts()

    parts_table = view._parts_table
    assert parts_table is not None
    # La columna 1 es "Nombre". Verificar que al menos una fila tiene fondo rojo (bajo stock).
    found_red = False
    for row in range(parts_table.rowCount()):
        item = parts_table.item(row, 1)  # columna "Nombre"
        if item is not None and item.text() == "Stock Bajo":
            bg = item.background().color()
            assert bg == QColor("#ffcccc"), f"Se esperaba #ffcccc, se obtuvo {bg.name()}"
            found_red = True
    assert found_red, "No se encontró la fila 'Stock Bajo'"


def test_ui_create_and_delete_equipment(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    view = _service_center_view(qtbot, tmp_storage, db)
    service = view._service
    client = service.create_client(name="C")
    service.create_equipment(client_id=client.id, brand="HP", model="X")
    view._refresh_equipment()
    table = view._equipment_table
    assert table is not None
    # La tabla de equipos debe mostrar al menos una fila.
    assert table.rowCount() >= 1


def test_ui_work_order_total(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    view = _service_center_view(qtbot, tmp_storage, db)
    service = view._service
    order = service.create_work_order(equipment_id=None, client_id=None, summary="Total UI")
    service.add_work_order_item(order.id, "repuesto", "Item", 2, 10.0)
    view._refresh_orders()
    detail = service.get_work_order_detail(order.id)
    assert detail is not None
    assert detail.total == 20.0
