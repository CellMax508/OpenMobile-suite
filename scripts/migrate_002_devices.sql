-- Migración 002: historial de conexiones de dispositivos (ETAPA 3)
-- Aplicar al arranque si meta.schema_version < 2

CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    connected_at TEXT NOT NULL,
    disconnected_at TEXT,
    transport TEXT NOT NULL,          -- adb | fastboot | usb
    state TEXT NOT NULL,              -- device | unauthorized | offline | fastboot | usb
    serial TEXT,                      -- NULL salvo autorización explícita
    vendor_id TEXT,
    product_id TEXT,
    manufacturer TEXT,
    model TEXT,
    product TEXT,
    device TEXT,
    android_version TEXT,
    sdk TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_devices_connected_at ON devices(connected_at);
CREATE INDEX IF NOT EXISTS idx_devices_serial ON devices(serial);
