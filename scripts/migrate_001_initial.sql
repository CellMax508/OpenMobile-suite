-- Migración 001: esquema inicial de OpenMobile Suite
-- Aplicar al arranque si meta.schema_version < 1

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    actor TEXT NOT NULL DEFAULT 'system',
    action TEXT NOT NULL,
    target TEXT,
    result TEXT NOT NULL,
    details TEXT
);

CREATE TABLE IF NOT EXISTS config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS storage_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    data_root TEXT NOT NULL,
    writable INTEGER NOT NULL DEFAULT 0,
    limited_mode INTEGER NOT NULL DEFAULT 0,
    checked_at TEXT NOT NULL
);

INSERT OR IGNORE INTO meta (key, value, updated_at)
VALUES ('schema_version', '1', datetime('now'));

INSERT OR IGNORE INTO meta (key, value, updated_at)
VALUES ('app_name', 'openmobile-suite', datetime('now'));

CREATE INDEX IF NOT EXISTS idx_audit_log_timestamp ON audit_log(timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_log_action ON audit_log(action);
CREATE INDEX IF NOT EXISTS idx_audit_log_result ON audit_log(result);
