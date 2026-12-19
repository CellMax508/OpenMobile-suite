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

## 3. Migración inicial

Archivo: `scripts/migrate_001_initial.sql` (aplicado al arranque si el esquema
versión es menor a 1).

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

## 5. Extensiones futuras (etapas 3-10)

- `devices` — historial de conexiones USB/ADB/fastboot.
- `diagnostic_reports` — informes técnicos generados.
- `firmware_catalog` — catálogo local de firmware importado por el usuario.
- `clients`, `equipment`, `work_orders` — servicio técnico (etapa 9).

Ninguna de estas tablas se crea en la ETAPA 1.
