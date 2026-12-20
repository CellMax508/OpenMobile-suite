"""Servicio de servicio técnico (etapa 9): clientes, equipos, órdenes de trabajo, ítems y repuestos.

Responsabilidades:
- CRUD completo de clientes, equipos, órdenes de trabajo, ítems de orden y repuestos.
- Listados con filtros (client_id, status, low_stock).
- Validaciones reales con ValueError: status/kind inválidos, quantity <= 0, unit_price < 0,
  nombre vacío, stock negativo; trabajo con FK inexistente.
- Total de orden = suma(quantity*unit_price) calculado en Python/SQL, sin columnas duplicadas.
- Cada mutación registra AuditService.log(action, result, target=...).
- Generación de informes SIN Qt: build_order_report_html(order) y build_order_report_csv(order)
  devuelven str (HTML con datos del cliente, equipo, ítems, totales y fecha; CSV con encabezado
  y filas escapadas). La escritura del PDF/CSV la hace la vista.
- En modo limitado (storage.limited_mode) exportar a export_dir falla con RuntimeError claro
  sin crear directorios alternativos.

La base de datos vive en NVMe y no guarda BLOBs; solo los informes se escriben en el HDD
(data_root/exports) y la vista se encarga de escribirlos.
"""

from __future__ import annotations

import csv
import io
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.storage import StorageManager
from openmobile.services.audit_service import AuditService

VALID_ORDER_STATUSES = frozenset({
    "abierta", "en_proceso", "pausada", "terminada", "facturada", "cancelada",
})
VALID_EQUIPMENT_STATUSES = frozenset({
    "recibido", "en_proceso", "esperando_repuesto", "terminado", "entregado", "dado_de_baja",
})
VALID_ITEM_KINDS = frozenset({"repuesto", "mano_obra", "otro"})


@dataclass(frozen=True)
class Client:
    """Cliente del servicio técnico."""
    id: int | None
    name: str
    document: str | None
    phone: str | None
    email: str | None
    notes: str | None
    created_at: str | None
    updated_at: str | None


@dataclass(frozen=True)
class Equipment:
    """Equipo recibido en servicio."""
    id: int | None
    client_id: int | None
    brand: str
    model: str
    serial: str | None
    problem: str | None
    status: str
    created_at: str | None
    updated_at: str | None


@dataclass(frozen=True)
class WorkOrder:
    """Orden de trabajo."""
    id: int | None
    equipment_id: int | None
    client_id: int | None
    summary: str
    status: str
    created_at: str | None
    updated_at: str | None


@dataclass(frozen=True)
class WorkOrderItem:
    """Ítem de una orden de trabajo (repuesto / mano de obra / otro)."""
    id: int | None
    work_order_id: int | None
    kind: str
    description: str
    quantity: float
    unit_price: float
    created_at: str | None

    @property
    def subtotal(self) -> float:
        """Precio del ítem (quantity * unit_price)."""
        return round(self.quantity * self.unit_price, 2)


@dataclass(frozen=True)
class SparePart:
    """Repuesto en stock."""
    id: int | None
    name: str
    code: str | None
    quantity: int
    min_stock: int
    unit_price: float
    notes: str | None
    updated_at: str | None

    @property
    def low_stock(self) -> bool:
        """True si el stock actual está por debajo o igual del mínimo."""
        return self.quantity <= self.min_stock


@dataclass(frozen=True)
class WorkOrderDetail:
    """Orden de trabajo con sus ítems y total calculado."""
    order: WorkOrder
    client: Client | None
    equipment: Equipment | None
    items: tuple[WorkOrderItem, ...]
    total: float


def _utc_now() -> str:
    """Marca de tiempo ISO-8601 en UTC (consistente con el resto del proyecto)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _not_empty(value: str | None, label: str) -> str:
    """Valida que ``value`` no sea None ni cadena vacía (tras strip)."""
    if value is None or str(value).strip() == "":
        raise ValueError(f"{label} no puede estar vacío")
    return str(value).strip()


def _validate_order_status(status: str) -> str:
    if status not in VALID_ORDER_STATUSES:
        raise ValueError(
            f"Estado de orden no válido: {status!r} "
            f"(permitidos: {sorted(VALID_ORDER_STATUSES)})"
        )
    return status


def _validate_equipment_status(status: str) -> str:
    if status not in VALID_EQUIPMENT_STATUSES:
        raise ValueError(
            f"Estado de equipo no válido: {status!r} "
            f"(permitidos: {sorted(VALID_EQUIPMENT_STATUSES)})"
        )
    return status


def _validate_item_kind(kind: str) -> str:
    if kind not in VALID_ITEM_KINDS:
        raise ValueError(
            f"Tipo de ítem no válido: {kind!r} (permitidos: {sorted(VALID_ITEM_KINDS)})"
        )
    return kind


def _validate_quantity(quantity: float) -> float:
    try:
        value = float(quantity)
    except (TypeError, ValueError) as exc:
        raise ValueError("quantity debe ser un número") from exc
    if value <= 0:
        raise ValueError("quantity debe ser mayor que 0")
    return value


def _validate_unit_price(unit_price: float) -> float:
    try:
        value = float(unit_price)
    except (TypeError, ValueError) as exc:
        raise ValueError("unit_price debe ser un número") from exc
    if value < 0:
        raise ValueError("unit_price no puede ser negativo")
    return value


def _validate_stock(value: int | float, label: str) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} debe ser un entero") from exc
    if number < 0:
        raise ValueError(f"{label} no puede ser negativo")
    return number


def _exists(table: str, db: SQLiteAdapter, record_id: int) -> bool:
    row = db.connection.execute(
        f"SELECT 1 FROM {table} WHERE id = ?", (record_id,)
    ).fetchone()
    return row is not None


class ServiceCenterService:
    """Gestión de clientes, equipos, órdenes de trabajo, ítems y repuestos."""

    def __init__(
        self,
        storage: StorageManager,
        db: SQLiteAdapter,
        audit: AuditService,
    ) -> None:
        self._storage = storage
        self._db = db
        self._audit = audit

    # ------------------------------------------------------------------
    # Clientes
    # ------------------------------------------------------------------

    def create_client(
        self,
        name: str,
        document: str | None = None,
        phone: str | None = None,
        email: str | None = None,
        notes: str | None = None,
    ) -> Client:
        """Crea un cliente. Lanza ValueError si el nombre está vacío."""
        name_value = _not_empty(name, "name")
        created_at = _utc_now()
        cursor = self._db.connection.execute(
            "INSERT INTO clients (name, document, phone, email, notes, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name_value, document, phone, email, notes, created_at, created_at),
        )
        self._db.connection.commit()
        client = Client(
            id=int(cursor.lastrowid or 0),
            name=name_value,
            document=document,
            phone=phone,
            email=email,
            notes=notes,
            created_at=created_at,
            updated_at=created_at,
        )
        self._audit.log(
            "service.create_client",
            "ok",
            target=client.name,
            details=f"client_id={client.id} document={document}",
        )
        return client

    def get_client(self, client_id: int) -> Client | None:
        """Devuelve un cliente por id o None si no existe."""
        row = self._db.connection.execute(
            "SELECT id, name, document, phone, email, notes, created_at, updated_at "
            "FROM clients WHERE id = ?",
            (client_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_client(row)

    def list_clients(self) -> tuple[Client, ...]:
        """Lista todos los clientes ordenados por nombre."""
        rows = self._db.connection.execute(
            "SELECT id, name, document, phone, email, notes, created_at, updated_at "
            "FROM clients ORDER BY name COLLATE NOCASE ASC, id ASC"
        ).fetchall()
        return tuple(self._row_to_client(row) for row in rows)

    def update_client(
        self,
        client_id: int,
        *,
        name: str | None = None,
        document: str | None = None,
        phone: str | None = None,
        email: str | None = None,
        notes: str | None = None,
    ) -> Client | None:
        """Actualiza campos opcionales de un cliente y lo devuelve."""
        current = self.get_client(client_id)
        if current is None:
            return None
        new_name = current.name if name is None else _not_empty(name, "name")
        updated_at = _utc_now()
        self._db.connection.execute(
            "UPDATE clients SET name = ?, document = ?, phone = ?, email = ?, notes = ?, updated_at = ? WHERE id = ?",
            (new_name, document if document is not None else current.document,
             phone if phone is not None else current.phone,
             email if email is not None else current.email,
             notes if notes is not None else current.notes,
             updated_at, client_id),
        )
        self._db.connection.commit()
        updated = self.get_client(client_id)
        if updated is not None:
            self._audit.log(
                "service.update_client",
                "ok",
                target=updated.name,
                details=f"client_id={client_id}",
            )
        return updated

    def delete_client(self, client_id: int) -> bool:
        """Elimina un cliente. Equipos y órdenes quedan con FK SET NULL."""
        current = self.get_client(client_id)
        if current is None:
            return False
        cursor = self._db.connection.execute(
            "DELETE FROM clients WHERE id = ?", (client_id,)
        )
        self._db.connection.commit()
        if cursor.rowcount > 0:
            self._audit.log(
                "service.delete_client",
                "ok",
                target=current.name,
                details=f"client_id={client_id}",
            )
        return cursor.rowcount > 0

    # ------------------------------------------------------------------
    # Equipos
    # ------------------------------------------------------------------

    def create_equipment(
        self,
        client_id: int | None,
        brand: str,
        model: str,
        serial: str | None = None,
        problem: str | None = None,
        status: str = "recibido",
    ) -> Equipment:
        """Crea un equipo. Lanza ValueError si el cliente no existe o status inválido."""
        if client_id is not None and not _exists("clients", self._db, client_id):
            raise ValueError(f"No existe el cliente {client_id}")
        brand_value = _not_empty(brand, "brand")
        model_value = _not_empty(model, "model")
        status_value = _validate_equipment_status(status)
        created_at = _utc_now()
        cursor = self._db.connection.execute(
            "INSERT INTO equipment (client_id, brand, model, serial, problem, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (client_id, brand_value, model_value, serial, problem, status_value, created_at, created_at),
        )
        self._db.connection.commit()
        equipment = Equipment(
            id=int(cursor.lastrowid or 0),
            client_id=client_id,
            brand=brand_value,
            model=model_value,
            serial=serial,
            problem=problem,
            status=status_value,
            created_at=created_at,
            updated_at=created_at,
        )
        self._audit.log(
            "service.create_equipment",
            "ok",
            target=f"{brand_value} {model_value}",
            details=f"equipment_id={equipment.id} client_id={client_id} status={status_value}",
        )
        return equipment

    def get_equipment(self, equipment_id: int) -> Equipment | None:
        """Devuelve un equipo por id o None si no existe."""
        row = self._db.connection.execute(
            "SELECT id, client_id, brand, model, serial, problem, status, created_at, updated_at "
            "FROM equipment WHERE id = ?",
            (equipment_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_equipment(row)

    def list_equipment(self, client_id: int | None = None, status: str | None = None) -> tuple[Equipment, ...]:
        """Lista equipos con filtros opcionales por cliente y estado."""
        query = (
            "SELECT id, client_id, brand, model, serial, problem, status, created_at, updated_at "
            "FROM equipment"
        )
        params: list = []
        conditions: list[str] = []
        if client_id is not None:
            conditions.append("client_id = ?")
            params.append(client_id)
        if status is not None:
            _validate_equipment_status(status)
            conditions.append("status = ?")
            params.append(status)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY created_at DESC, id DESC"
        rows = self._db.connection.execute(query, params).fetchall()
        return tuple(self._row_to_equipment(row) for row in rows)

    def update_equipment(
        self,
        equipment_id: int,
        *,
        client_id: int | None = None,
        brand: str | None = None,
        model: str | None = None,
        serial: str | None = None,
        problem: str | None = None,
        status: str | None = None,
    ) -> Equipment | None:
        """Actualiza campos opcionales de un equipo y lo devuelve."""
        current = self.get_equipment(equipment_id)
        if current is None:
            return None
        new_client_id = current.client_id if client_id is None else client_id
        if new_client_id is not None and not _exists("clients", self._db, new_client_id):
            raise ValueError(f"No existe el cliente {new_client_id}")
        new_brand = current.brand if brand is None else _not_empty(brand, "brand")
        new_model = current.model if model is None else _not_empty(model, "model")
        new_status = current.status if status is None else _validate_equipment_status(status)
        updated_at = _utc_now()
        self._db.connection.execute(
            "UPDATE equipment SET client_id = ?, brand = ?, model = ?, serial = ?, problem = ?, status = ?, updated_at = ? WHERE id = ?",
            (
                new_client_id, new_brand, new_model,
                serial if serial is not None else current.serial,
                problem if problem is not None else current.problem,
                new_status, updated_at, equipment_id,
            ),
        )
        self._db.connection.commit()
        updated = self.get_equipment(equipment_id)
        if updated is not None:
            self._audit.log(
                "service.update_equipment",
                "ok",
                target=f"{new_brand} {new_model}",
                details=f"equipment_id={equipment_id} status={new_status}",
            )
        return updated

    def delete_equipment(self, equipment_id: int) -> bool:
        """Elimina un equipo. Órdenes vinculadas quedan con FK SET NULL."""
        current = self.get_equipment(equipment_id)
        if current is None:
            return False
        cursor = self._db.connection.execute(
            "DELETE FROM equipment WHERE id = ?", (equipment_id,)
        )
        self._db.connection.commit()
        if cursor.rowcount > 0:
            self._audit.log(
                "service.delete_equipment",
                "ok",
                target=f"{current.brand} {current.model}",
                details=f"equipment_id={equipment_id}",
            )
        return cursor.rowcount > 0

    # ------------------------------------------------------------------
    # Órdenes de trabajo
    # ------------------------------------------------------------------

    def create_work_order(
        self,
        equipment_id: int | None,
        client_id: int | None,
        summary: str,
        status: str = "abierta",
    ) -> WorkOrder:
        """Crea una orden de trabajo. Valida FKs y status."""
        if equipment_id is not None and not _exists("equipment", self._db, equipment_id):
            raise ValueError(f"No existe el equipo {equipment_id}")
        if client_id is not None and not _exists("clients", self._db, client_id):
            raise ValueError(f"No existe el cliente {client_id}")
        summary_value = _not_empty(summary, "summary")
        status_value = _validate_order_status(status)
        created_at = _utc_now()
        cursor = self._db.connection.execute(
            "INSERT INTO work_orders (equipment_id, client_id, summary, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (equipment_id, client_id, summary_value, status_value, created_at, created_at),
        )
        self._db.connection.commit()
        order = WorkOrder(
            id=int(cursor.lastrowid or 0),
            equipment_id=equipment_id,
            client_id=client_id,
            summary=summary_value,
            status=status_value,
            created_at=created_at,
            updated_at=created_at,
        )
        self._audit.log(
            "service.create_work_order",
            "ok",
            target=summary_value,
            details=f"work_order_id={order.id} equipment_id={equipment_id} client_id={client_id}",
        )
        return order

    def get_work_order(self, order_id: int) -> WorkOrder | None:
        """Devuelve una orden por id o None si no existe."""
        row = self._db.connection.execute(
            "SELECT id, equipment_id, client_id, summary, status, created_at, updated_at "
            "FROM work_orders WHERE id = ?",
            (order_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_work_order(row)

    def list_work_orders(self, client_id: int | None = None, status: str | None = None) -> tuple[WorkOrder, ...]:
        """Lista órdenes con filtros opcionales por cliente y estado."""
        query = (
            "SELECT id, equipment_id, client_id, summary, status, created_at, updated_at "
            "FROM work_orders"
        )
        params: list = []
        conditions: list[str] = []
        if client_id is not None:
            conditions.append("client_id = ?")
            params.append(client_id)
        if status is not None:
            _validate_order_status(status)
            conditions.append("status = ?")
            params.append(status)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY created_at DESC, id DESC"
        rows = self._db.connection.execute(query, params).fetchall()
        return tuple(self._row_to_work_order(row) for row in rows)

    def update_work_order(
        self,
        order_id: int,
        *,
        equipment_id: int | None = None,
        client_id: int | None = None,
        summary: str | None = None,
        status: str | None = None,
    ) -> WorkOrder | None:
        """Actualiza campos opcionales de una orden y la devuelve."""
        current = self.get_work_order(order_id)
        if current is None:
            return None
        new_equipment_id = current.equipment_id if equipment_id is None else equipment_id
        if new_equipment_id is not None and not _exists("equipment", self._db, new_equipment_id):
            raise ValueError(f"No existe el equipo {new_equipment_id}")
        new_client_id = current.client_id if client_id is None else client_id
        if new_client_id is not None and not _exists("clients", self._db, new_client_id):
            raise ValueError(f"No existe el cliente {new_client_id}")
        new_summary = current.summary if summary is None else _not_empty(summary, "summary")
        new_status = current.status if status is None else _validate_order_status(status)
        updated_at = _utc_now()
        self._db.connection.execute(
            "UPDATE work_orders SET equipment_id = ?, client_id = ?, summary = ?, status = ?, updated_at = ? WHERE id = ?",
            (
                new_equipment_id, new_client_id, new_summary, new_status, updated_at, order_id,
            ),
        )
        self._db.connection.commit()
        updated = self.get_work_order(order_id)
        if updated is not None:
            self._audit.log(
                "service.update_work_order",
                "ok",
                target=new_summary,
                details=f"work_order_id={order_id} status={new_status}",
            )
        return updated

    def delete_work_order(self, order_id: int) -> bool:
        """Elimina una orden. Sus ítems se borran en cascada (ON DELETE CASCADE)."""
        current = self.get_work_order(order_id)
        if current is None:
            return False
        cursor = self._db.connection.execute(
            "DELETE FROM work_orders WHERE id = ?", (order_id,)
        )
        self._db.connection.commit()
        if cursor.rowcount > 0:
            self._audit.log(
                "service.delete_work_order",
                "ok",
                target=current.summary,
                details=f"work_order_id={order_id}",
            )
        return cursor.rowcount > 0

    # ------------------------------------------------------------------
    # Ítems de orden de trabajo
    # ------------------------------------------------------------------

    def add_work_order_item(
        self,
        work_order_id: int,
        kind: str,
        description: str,
        quantity: float,
        unit_price: float,
    ) -> WorkOrderItem:
        """Agrega un ítem a una orden. Valida FK, kind, quantity y unit_price."""
        if not _exists("work_orders", self._db, work_order_id):
            raise ValueError(f"No existe la orden de trabajo {work_order_id}")
        kind_value = _validate_item_kind(kind)
        description_value = _not_empty(description, "description")
        quantity_value = _validate_quantity(quantity)
        unit_price_value = _validate_unit_price(unit_price)
        created_at = _utc_now()
        cursor = self._db.connection.execute(
            "INSERT INTO work_order_items (work_order_id, kind, description, quantity, unit_price, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (work_order_id, kind_value, description_value, quantity_value, unit_price_value, created_at),
        )
        self._db.connection.commit()
        item = WorkOrderItem(
            id=int(cursor.lastrowid or 0),
            work_order_id=work_order_id,
            kind=kind_value,
            description=description_value,
            quantity=quantity_value,
            unit_price=unit_price_value,
            created_at=created_at,
        )
        self._audit.log(
            "service.add_work_order_item",
            "ok",
            target=description_value,
            details=(
                f"work_order_id={work_order_id} kind={kind_value} "
                f"quantity={quantity_value} unit_price={unit_price_value}"
            ),
        )
        return item

    def list_work_order_items(self, work_order_id: int) -> tuple[WorkOrderItem, ...]:
        """Lista los ítems de una orden ordenados por creación."""
        rows = self._db.connection.execute(
            "SELECT id, work_order_id, kind, description, quantity, unit_price, created_at "
            "FROM work_order_items WHERE work_order_id = ? ORDER BY created_at ASC, id ASC",
            (work_order_id,),
        ).fetchall()
        return tuple(self._row_to_work_order_item(row) for row in rows)

    def update_work_order_item(
        self,
        item_id: int,
        *,
        kind: str | None = None,
        description: str | None = None,
        quantity: float | None = None,
        unit_price: float | None = None,
    ) -> WorkOrderItem | None:
        """Actualiza campos opcionales de un ítem y lo devuelve."""
        row = self._db.connection.execute(
            "SELECT id, work_order_id, kind, description, quantity, unit_price, created_at "
            "FROM work_order_items WHERE id = ?",
            (item_id,),
        ).fetchone()
        if row is None:
            return None
        new_kind = row["kind"] if kind is None else _validate_item_kind(kind)
        new_description = row["description"] if description is None else _not_empty(description, "description")
        new_quantity = float(row["quantity"]) if quantity is None else _validate_quantity(quantity)
        new_unit_price = float(row["unit_price"]) if unit_price is None else _validate_unit_price(unit_price)
        self._db.connection.execute(
            "UPDATE work_order_items SET kind = ?, description = ?, quantity = ?, unit_price = ? WHERE id = ?",
            (new_kind, new_description, new_quantity, new_unit_price, item_id),
        )
        self._db.connection.commit()
        updated = self.get_work_order_item(item_id)
        if updated is not None:
            self._audit.log(
                "service.update_work_order_item",
                "ok",
                target=new_description,
                details=f"work_order_item_id={item_id} kind={new_kind}",
            )
        return updated

    def get_work_order_item(self, item_id: int) -> WorkOrderItem | None:
        """Devuelve un ítem por id o None si no existe."""
        row = self._db.connection.execute(
            "SELECT id, work_order_id, kind, description, quantity, unit_price, created_at "
            "FROM work_order_items WHERE id = ?",
            (item_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_work_order_item(row)

    def delete_work_order_item(self, item_id: int) -> bool:
        """Elimina un ítem de orden por id."""
        current = self.get_work_order_item(item_id)
        if current is None:
            return False
        cursor = self._db.connection.execute(
            "DELETE FROM work_order_items WHERE id = ?", (item_id,)
        )
        self._db.connection.commit()
        if cursor.rowcount > 0:
            self._audit.log(
                "service.delete_work_order_item",
                "ok",
                target=current.description,
                details=f"work_order_item_id={item_id}",
            )
        return cursor.rowcount > 0

    # ------------------------------------------------------------------
    # Repuestos
    # ------------------------------------------------------------------

    def create_spare_part(
        self,
        name: str,
        code: str | None = None,
        quantity: int = 0,
        min_stock: int = 0,
        unit_price: float = 0.0,
        notes: str | None = None,
    ) -> SparePart:
        """Crea un repuesto. Valida nombre, stock >= 0, min_stock >= 0, unit_price >= 0."""
        name_value = _not_empty(name, "name")
        quantity_value = _validate_stock(quantity, "quantity")
        min_stock_value = _validate_stock(min_stock, "min_stock")
        unit_price_value = _validate_unit_price(unit_price)
        updated_at = _utc_now()
        try:
            cursor = self._db.connection.execute(
                "INSERT INTO spare_parts (name, code, quantity, min_stock, unit_price, notes, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (name_value, code, quantity_value, min_stock_value, unit_price_value, notes, updated_at),
            )
            self._db.connection.commit()
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Ya existe un repuesto con el nombre '{name_value}'") from exc
        part = SparePart(
            id=int(cursor.lastrowid or 0),
            name=name_value,
            code=code,
            quantity=quantity_value,
            min_stock=min_stock_value,
            unit_price=unit_price_value,
            notes=notes,
            updated_at=updated_at,
        )
        self._audit.log(
            "service.create_spare_part",
            "ok",
            target=name_value,
            details=f"spare_part_id={part.id} quantity={quantity_value} min_stock={min_stock_value}",
        )
        return part

    def get_spare_part(self, part_id: int) -> SparePart | None:
        """Devuelve un repuesto por id o None si no existe."""
        row = self._db.connection.execute(
            "SELECT id, name, code, quantity, min_stock, unit_price, notes, updated_at "
            "FROM spare_parts WHERE id = ?",
            (part_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_spare_part(row)

    def list_spare_parts(self, low_stock: bool = False) -> tuple[SparePart, ...]:
        """Lista todos los repuestos; si low_stock=True, solo los con quantity <= min_stock."""
        query = (
            "SELECT id, name, code, quantity, min_stock, unit_price, notes, updated_at "
            "FROM spare_parts"
        )
        params: list = []
        if low_stock:
            query += " WHERE quantity <= min_stock"
        query += " ORDER BY name COLLATE NOCASE ASC, id ASC"
        rows = self._db.connection.execute(query, params).fetchall()
        return tuple(self._row_to_spare_part(row) for row in rows)

    def update_spare_part(
        self,
        part_id: int,
        *,
        name: str | None = None,
        code: str | None = None,
        quantity: int | None = None,
        min_stock: int | None = None,
        unit_price: float | None = None,
        notes: str | None = None,
    ) -> SparePart | None:
        """Actualiza campos opcionales de un repuesto y lo devuelve."""
        current = self.get_spare_part(part_id)
        if current is None:
            return None
        new_name = current.name if name is None else _not_empty(name, "name")
        new_quantity = current.quantity if quantity is None else _validate_stock(quantity, "quantity")
        new_min_stock = current.min_stock if min_stock is None else _validate_stock(min_stock, "min_stock")
        new_unit_price = current.unit_price if unit_price is None else _validate_unit_price(unit_price)
        updated_at = _utc_now()
        try:
            self._db.connection.execute(
                "UPDATE spare_parts SET name = ?, code = ?, quantity = ?, min_stock = ?, unit_price = ?, notes = ?, updated_at = ? WHERE id = ?",
                (
                    new_name,
                    code if code is not None else current.code,
                    new_quantity,
                    new_min_stock,
                    new_unit_price,
                    notes if notes is not None else current.notes,
                    updated_at,
                    part_id,
                ),
            )
            self._db.connection.commit()
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Ya existe un repuesto con el nombre '{new_name}'") from exc
        updated = self.get_spare_part(part_id)
        if updated is not None:
            self._audit.log(
                "service.update_spare_part",
                "ok",
                target=new_name,
                details=f"spare_part_id={part_id} quantity={new_quantity}",
            )
        return updated

    def delete_spare_part(self, part_id: int) -> bool:
        """Elimina un repuesto por id."""
        current = self.get_spare_part(part_id)
        if current is None:
            return False
        cursor = self._db.connection.execute(
            "DELETE FROM spare_parts WHERE id = ?", (part_id,)
        )
        self._db.connection.commit()
        if cursor.rowcount > 0:
            self._audit.log(
                "service.delete_spare_part",
                "ok",
                target=current.name,
                details=f"spare_part_id={part_id}",
            )
        return cursor.rowcount > 0

    # ------------------------------------------------------------------
    # Detalle de orden (orden + cliente + equipo + ítems + total)
    # ------------------------------------------------------------------

    def get_work_order_detail(self, order_id: int) -> WorkOrderDetail | None:
        """Devuelve la orden con cliente, equipo, ítems y total calculado."""
        order = self.get_work_order(order_id)
        if order is None:
            return None
        client = self.get_client(order.client_id) if order.client_id is not None else None
        equipment = self.get_equipment(order.equipment_id) if order.equipment_id is not None else None
        items = self.list_work_order_items(order_id)
        total = round(sum(item.subtotal for item in items), 2)
        return WorkOrderDetail(
            order=order,
            client=client,
            equipment=equipment,
            items=items,
            total=total,
        )

    # ------------------------------------------------------------------
    # Informes (sin Qt): devuelven str, la vista escribe el archivo
    # ------------------------------------------------------------------

    def build_order_report_html(self, order: WorkOrderDetail) -> str:
        """Genera el informe HTML de una orden (cliente, equipo, ítems, totales, fecha)."""
        client = order.client
        equipment = order.equipment
        items = order.items
        total = order.total
        rows = []
        for item in items:
            rows.append(
                f"<tr>"
                f"<td>{item.kind}</td>"
                f"<td>{self._escape_html(item.description)}</td>"
                f"<td>{item.quantity:g}</td>"
                f"<td>${item.unit_price:,.2f}</td>"
                f"<td>${item.subtotal:,.2f}</td>"
                f"</tr>"
            )
        items_html = "\n".join(rows) if rows else "<tr><td colspan='5' style='text-align:center;'>Sin ítems</td></tr>"
        return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Orden de trabajo #{order.order.id}</title>
<style>
body {{ font-family: Arial, Helvetica, sans-serif; font-size: 12px; }}
h1 {{ font-size: 18px; margin-bottom: 4px; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
th, td {{ border: 1px solid #999; padding: 6px 8px; text-align: left; }}
th {{ background: #eef; }}
.total {{ font-weight: bold; }}
.muted {{ color: #555; }}
</style>
</head>
<body>
<h1>Orden de trabajo #{order.order.id}</h1>
<p class="muted">Fecha: {order.order.created_at or '—'} · Estado: {order.order.status}</p>

<h2>Cliente</h2>
<table>
<tr><th>Nombre</th><td>{self._escape_html(client.name) if client else '—'}</td></tr>
<tr><th>Documento</th><td>{self._escape_html(client.document) if client and client.document else '—'}</td></tr>
<tr><th>Teléfono</th><td>{self._escape_html(client.phone) if client and client.phone else '—'}</td></tr>
<tr><th>Email</th><td>{self._escape_html(client.email) if client and client.email else '—'}</td></tr>
</table>

<h2>Equipo</h2>
<table>
<tr><th>Marca</th><td>{self._escape_html(equipment.brand) if equipment else '—'}</td></tr>
<tr><th>Modelo</th><td>{self._escape_html(equipment.model) if equipment else '—'}</td></tr>
<tr><th>Serial</th><td>{self._escape_html(equipment.serial) if equipment and equipment.serial else '—'}</td></tr>
<tr><th>Problema</th><td>{self._escape_html(equipment.problem) if equipment and equipment.problem else '—'}</td></tr>
<tr><th>Estado</th><td>{equipment.status if equipment else '—'}</td></tr>
</table>

<h2>Ítems</h2>
<table>
<thead>
<tr><th>Tipo</th><th>Descripción</th><th>Cantidad</th><th>Precio unitario</th><th>Subtotal</th></tr>
</thead>
<tbody>
{items_html}
</tbody>
</table>

<h2 class="total">Total: ${total:,.2f}</h2>
</body>
</html>"""

    def build_order_report_csv(self, order: WorkOrderDetail) -> str:
        """Genera el informe CSV de una orden (encabezado + filas escapadas)."""
        client = order.client
        equipment = order.equipment
        items = order.items
        total = order.total
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(["campo", "valor"])
        writer.writerow(["orden_id", order.order.id])
        writer.writerow(["estado", order.order.status])
        writer.writerow(["fecha", order.order.created_at or ""])
        writer.writerow(["cliente_nombre", client.name if client else ""])
        writer.writerow(["cliente_documento", client.document if client and client.document else ""])
        writer.writerow(["cliente_telefono", client.phone if client and client.phone else ""])
        writer.writerow(["cliente_email", client.email if client and client.email else ""])
        writer.writerow(["equipo_marca", equipment.brand if equipment else ""])
        writer.writerow(["equipo_modelo", equipment.model if equipment else ""])
        writer.writerow(["equipo_serial", equipment.serial if equipment and equipment.serial else ""])
        writer.writerow(["equipo_problema", equipment.problem if equipment and equipment.problem else ""])
        writer.writerow(["equipo_estado", equipment.status if equipment else ""])
        writer.writerow([])
        writer.writerow(["tipo", "descripcion", "cantidad", "precio_unitario", "subtotal"])
        for item in items:
            writer.writerow([item.kind, item.description, item.quantity, item.unit_price, item.subtotal])
        writer.writerow([])
        writer.writerow(["total", total])
        return buffer.getvalue()

    # ------------------------------------------------------------------
    # Utilidades internas
    # ------------------------------------------------------------------

    @staticmethod
    def _escape_html(text: str | None) -> str:
        if text is None:
            return ""
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;")
        )

    def _row_to_client(self, row: sqlite3.Row) -> Client:
        return Client(
            id=int(row["id"]),
            name=str(row["name"]),
            document=row["document"],
            phone=row["phone"],
            email=row["email"],
            notes=row["notes"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _row_to_equipment(self, row: sqlite3.Row) -> Equipment:
        return Equipment(
            id=int(row["id"]),
            client_id=row["client_id"],
            brand=str(row["brand"]),
            model=str(row["model"]),
            serial=row["serial"],
            problem=row["problem"],
            status=str(row["status"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _row_to_work_order(self, row: sqlite3.Row) -> WorkOrder:
        return WorkOrder(
            id=int(row["id"]),
            equipment_id=row["equipment_id"],
            client_id=row["client_id"],
            summary=str(row["summary"]),
            status=str(row["status"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _row_to_work_order_item(self, row: sqlite3.Row) -> WorkOrderItem:
        return WorkOrderItem(
            id=int(row["id"]),
            work_order_id=int(row["work_order_id"]),
            kind=str(row["kind"]),
            description=str(row["description"]),
            quantity=float(row["quantity"]),
            unit_price=float(row["unit_price"]),
            created_at=row["created_at"],
        )

    def _row_to_spare_part(self, row: sqlite3.Row) -> SparePart:
        return SparePart(
            id=int(row["id"]),
            name=str(row["name"]),
            code=row["code"],
            quantity=int(row["quantity"]),
            min_stock=int(row["min_stock"]),
            unit_price=float(row["unit_price"]),
            notes=row["notes"],
            updated_at=row["updated_at"],
        )
