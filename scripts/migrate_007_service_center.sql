-- Migración 007: servicio técnico (etapa 9).
--
-- Modelo: clientes, equipos, órdenes de trabajo, ítems de orden y repuestos.
-- Política de almacenamiento: la DB NO guarda BLOBs. Todo vive en tablas
-- relacionales en NVMe; los informes (PDF/CSV) se escriben en el HDD
-- (data_root/exports) y los adjuntos no forman parte de esta etapa.
--
-- Relaciones de integridad:
--   equipment.client_id        -> clients(id) ON DELETE SET NULL
--   work_orders.equipment_id   -> equipment(id) ON DELETE SET NULL
--   work_orders.client_id      -> clients(id)   ON DELETE SET NULL
--   work_order_items.work_order_id -> work_orders(id) ON DELETE CASCADE

CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    document TEXT,
    phone TEXT,
    email TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_clients_name ON clients (name);

CREATE TABLE IF NOT EXISTS equipment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER
        REFERENCES clients(id) ON DELETE SET NULL,
    brand TEXT NOT NULL,
    model TEXT NOT NULL,
    serial TEXT,
    problem TEXT,
    status TEXT NOT NULL CHECK (status IN (
        'recibido', 'en_proceso', 'esperando_repuesto',
        'terminado', 'entregado', 'dado_de_baja'
    )),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_equipment_client_id ON equipment (client_id);

CREATE TABLE IF NOT EXISTS work_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_id INTEGER
        REFERENCES equipment(id) ON DELETE SET NULL,
    client_id INTEGER
        REFERENCES clients(id) ON DELETE SET NULL,
    summary TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN (
        'abierta', 'en_proceso', 'pausada',
        'terminada', 'facturada', 'cancelada'
    )),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_work_orders_equipment_id ON work_orders (equipment_id);
CREATE INDEX IF NOT EXISTS idx_work_orders_client_id ON work_orders (client_id);

CREATE TABLE IF NOT EXISTS work_order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    work_order_id INTEGER NOT NULL
        REFERENCES work_orders(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('repuesto', 'mano_obra', 'otro')),
    description TEXT NOT NULL,
    quantity REAL NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_work_order_items_work_order_id
    ON work_order_items (work_order_id);

CREATE TABLE IF NOT EXISTS spare_parts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    code TEXT,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    min_stock INTEGER NOT NULL CHECK (min_stock >= 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    notes TEXT,
    updated_at TEXT NOT NULL
);
