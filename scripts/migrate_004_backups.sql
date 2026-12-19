-- Migración 004: backups de aplicaciones
CREATE TABLE IF NOT EXISTS app_backups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    package_name TEXT NOT NULL,       -- ID del paquete Android
    filename TEXT NOT NULL,           -- nombre del archivo en HDD (único: paquete_serial_tipo_timestamp)
    rel_path TEXT NOT NULL,           -- ruta relativa al data_root (convención: backups/...)
    sha256 TEXT NOT NULL,             -- checksum verificado
    size_bytes INTEGER NOT NULL,      -- tamaño en bytes
    device_serial TEXT NOT NULL,      -- dispositivo al que pertenece
    created_at TEXT NOT NULL,         -- ISO 8601 UTC
    backup_type TEXT NOT NULL DEFAULT 'apk'   -- 'apk' o 'data'
);

CREATE INDEX IF NOT EXISTS idx_app_backups_package_name ON app_backups(package_name);
CREATE INDEX IF NOT EXISTS idx_app_backups_device_serial ON app_backups(device_serial);
CREATE INDEX IF NOT EXISTS idx_app_backups_sha256 ON app_backups(sha256);

UPDATE meta SET value = '4', updated_at = datetime('now') WHERE key = 'schema_version';
