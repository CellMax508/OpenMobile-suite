-- Migración 004: backups de aplicaciones
-- La columna backup_type se agrega en la migración 005.
CREATE TABLE IF NOT EXISTS app_backups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    package_name TEXT NOT NULL,
    filename TEXT NOT NULL,
    rel_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    device_serial TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_app_backups_package_name ON app_backups(package_name);
CREATE INDEX IF NOT EXISTS idx_app_backups_device_serial ON app_backups(device_serial);
CREATE INDEX IF NOT EXISTS idx_app_backups_sha256 ON app_backups(sha256);
