# Esquema SQLite inicial — OpenMobile Suite

> Esquema de la ETAPA 1. Tablas base para auditoría, configuración y registro
> de eventos. Se extiende en etapas posteriores (dispositivos, diagnóstico,
> firmware, servicio técnico, etc.).

## 1. Principios

- `journal_mode=WAL`, `synchronous=NORMAL`, `foreign_keys=ON`,
  `busy_timeout=5000`.
- Nunca se guardan BLOBs: solo rutas relativas al data root, SHA-256 y tamaño.
- Todas las tablas tienen `created_at` y `updated_at` en ISO 8601 UTC.
- `audit_log` registra quién, qué, cuándo y resultado de cada operación
  relevante.

## 2. Tablas

### `meta` — metadatos de la base de datos

Clave-valor para versión del esquema y datos de la aplicación.

```sql
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

### `audit_log` — auditoría de operaciones

```sql
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,          -- ISO 8601 UTC
    actor TEXT NOT NULL DEFAULT 'system', -- usuario o componente que actúa
    action TEXT NOT NULL,             -- ej. 'storage_check', 'db_migrate'
    target TEXT,                      -- objeto sobre el que se actúa
    result TEXT NOT NULL,             -- 'ok', 'error', 'limited_mode'
    details TEXT                      -- JSON opcional con contexto
);
```

### `config` — configuración de la aplicación

```sql
CREATE TABLE IF NOT EXISTS config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

### `storage_state` — estado del storage en el último arranque

```sql
CREATE TABLE IF NOT EXISTS storage_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    data_root TEXT NOT NULL,
    writable INTEGER NOT NULL DEFAULT 0,  -- 0=false, 1=true
    limited_mode INTEGER NOT NULL DEFAULT 0,
    checked_at TEXT NOT NULL
);
```

## 3. Migraciones

Aplicadas al arranque en `SQLiteAdapter.connect()` si el esquema está
desactualizado.

Archivos:

- `scripts/migrate_001_initial.sql` — esquema inicial (versión 1).
- `scripts/migrate_002_devices.sql` — historial de conexiones (versión 2).
- `scripts/migrate_003_firmware.sql` — catálogo de firmware (versión 3).
- `scripts/migrate_004_backups.sql` — tabla `app_backups` (versión 4), **sin** columna `backup_type`.
- `scripts/migrate_005_backup_type.sql` — agrega `backup_type TEXT NOT NULL DEFAULT 'apk'` a `app_backups` (versión 5).
- `scripts/migrate_006_electronics.sql` — tablas `electronic_documents` y `electronic_annotations` (versión 6).
- `scripts/migrate_007_service_center.sql` — tablas `clients`, `equipment`, `work_orders`, `work_order_items` y `spare_parts` (versión 7).

`SCHEMA_VERSION` vive en `openmobile/adapters/sqlite_adapter.py` (valor actual: 7).

```sql
-- Migración 001: esquema inicial
PRAGMA foreign_keys = ON;

INSERT OR IGNORE INTO meta (key, value, updated_at)
VALUES ('schema_version', '1', datetime('now'));

INSERT OR IGNORE INTO meta (key, value, updated_at)
VALUES ('app_name', 'openmobile-suite', datetime('now'));
```

## 4. Índices

```sql
CREATE INDEX IF NOT EXISTS idx_audit_log_timestamp ON audit_log(timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_log_action ON audit_log(action);
CREATE INDEX IF NOT EXISTS idx_audit_log_result ON audit_log(result);
```

### `app_backups` — backups de aplicaciones (ETAPA 6)

```sql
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
```

Política de backups (ETAPA 6):
- Nunca se guardan BLOBs en SQLite: solo ruta relativa al data_root, SHA-256 y tamaño.
- El archivo se escribe con nombre único (`paquete_serial_tipo_timestamp`) y escritura atómica (`.part` + rename) para evitar sobrescritura y filas huérfanas.
- `rel_path` se resuelve siempre como `data_root / entry.rel_path` (ej. `backups/com.example.app_SERIAL.apk`).
- `backup_type` distingue `apk` (backup del APK instalado, `adb install -r` para restaurar) de `data` (datos de la app vía `adb backup`, restaurado con `adb restore`). Se agregó en la migración 005 con valor por defecto `'apk'`.

Restauración (ETAPA 6):
- Para `backup_type = 'apk'`: se verifica el checksum SHA-256 del archivo en HDD y se ejecuta `adb -s <serial> install -r <archivo>`.
- Para `backup_type = 'data'`: se verifica el checksum SHA-256 y se ejecuta `adb -s <serial> restore <archivo>`.
- Toda restauración requiere confirmación tipada `RESTAURAR <paquete>` antes de ejecutar el comando adb.

### `electronic_documents` — documentos electrónicos (ETAPA 8)

```sql
CREATE TABLE IF NOT EXISTS electronic_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL CHECK (kind IN ('pdf', 'image', 'gerber')),
    filename TEXT NOT NULL,
    rel_path TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_electronic_documents_kind
    ON electronic_documents (kind);
```

### `electronic_annotations` — anotaciones por página (ETAPA 8)

```sql
CREATE TABLE IF NOT EXISTS electronic_annotations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL
        REFERENCES electronic_documents(id) ON DELETE CASCADE,
    page INTEGER NOT NULL DEFAULT 0,
    x REAL NOT NULL CHECK (x >= 0.0 AND x <= 1.0),
    y REAL NOT NULL CHECK (y >= 0.0 AND y <= 1.0),
    kind TEXT NOT NULL CHECK (kind IN ('marker', 'note')),
    text TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_electronic_annotations_document
    ON electronic_annotations (document_id, page);
```

Política de electrónica (ETAPA 8):
- Nunca se guardan BLOBs: solo ruta relativa al data_root, SHA-256 y tamaño. El archivo vive en `data_root/electronics`.
- Las anotaciones usan coordenadas normalizadas (0..1) por página; no dependen del tamaño del renderizado.
- `ON DELETE CASCADE` en `electronic_annotations(document_id)`: borrar un documento borra sus anotaciones.

## 5. Extensiones futuras (etapas 3-10)

- `devices` — historial de conexiones USB/ADB/fastboot.
- `diagnostic_reports` — informes técnicos generados.
- `firmware_catalog` — catálogo local de firmware importado por el usuario.
- `clients`, `equipment`, `work_orders` — servicio técnico (etapa 9).

Ninguna de estas tablas se crea en la ETAPA 1.
