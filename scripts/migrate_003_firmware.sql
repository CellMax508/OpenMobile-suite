-- Migración 003: catálogo de firmware
CREATE TABLE IF NOT EXISTS firmware_catalog (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,           -- nombre del archivo en HDD
    rel_path TEXT NOT NULL,           -- ruta relativa al firmware_dir
    sha256 TEXT NOT NULL,             -- checksum verificado
    size_bytes INTEGER NOT NULL,      -- tamaño en bytes
    model TEXT,                       -- modelo opcional (ej. 'moto-g52')
    version TEXT,                     -- versión de firmware opcional
    created_at TEXT NOT NULL,         -- ISO 8601 UTC
    last_verified_at TEXT             -- última vez que se chequeó el SHA-256 en disco
);

CREATE INDEX IF NOT EXISTS idx_firmware_catalog_sha256 ON firmware_catalog(sha256);
CREATE INDEX IF NOT EXISTS idx_firmware_catalog_filename ON firmware_catalog(filename);
