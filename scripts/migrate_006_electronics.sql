-- Migración 006: documentos electrónicos (PDF, imágenes, Gerber) y anotaciones.
--
-- Política: la DB no guarda BLOBs. Solo se guarda la ruta RELATIVA al data
-- root (data_root/electronics), SHA-256, tamaño y fechas; el archivo vive
-- en el HDD. Las anotaciones son coordenadas normalizadas (0..1) por página,
-- no dependen del tamaño del renderizado.
--
-- Un Gerber multi-capas se modela como un único documento electronic_documents
-- con kind='gerber' y una fila por capa en la vista lógica del parser. El
-- parser deriva capas por atributos de extensión/comentario (*.gbr, *.gtl,
-- *.gbl, etc.) y no necesita tabla adicional para la ETAPA 8; si en el
-- futuro se necesita persistir capas por separado, se agrega una tabla
-- electronic_layers documentando el vínculo con electronic_documents(id).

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