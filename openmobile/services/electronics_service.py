"""Servicio de documentos electrónicos (PDF, imágenes y Gerber).

Responsabilidades:
- Copiar al HDD (``storage.paths.electronics_dir``) de forma atómica un archivo
  recibido, con nombre único, SHA-256 y tamaño.
- Registrar el documento en la tabla ``electronic_documents`` (sin BLOBs).
- Persistir anotaciones (marcadores y notas) por documento y página en
  ``electronic_annotations``, con coordenadas normalizadas 0..1.
- Auditar importaciones y modificaciones.

El servicio nunca simula datos: en modo limitado las operaciones de HDD
devuelven un error real y no crean directorios de respaldo.
"""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.storage import StorageManager
from openmobile.services.audit_service import AuditService

KIND_PDF = "pdf"
KIND_IMAGE = "image"
KIND_GERBER = "gerber"

VALID_KINDS = frozenset({KIND_PDF, KIND_IMAGE, KIND_GERBER})
VALID_ANNOTATION_KINDS = frozenset({"marker", "note"})
VALID_EXTENSIONS = {
    KIND_PDF: frozenset({".pdf"}),
    KIND_IMAGE: frozenset({".png", ".jpg", ".jpeg", ".bmp", ".gif"}),
    KIND_GERBER: frozenset({".gerber", ".gbr", ".gtl", ".gbl", ".gtp", ".gts", ".gm1"}),
}


@dataclass(frozen=True)
class ElectronicDocument:
    """Documento electrónico importado (metadatos, sin contenido)."""

    id: int
    kind: str
    filename: str
    rel_path: str
    sha256: str
    size_bytes: int
    created_at: str


@dataclass(frozen=True)
class ElectronicAnnotation:
    """Anotación de un documento en una página."""

    id: int
    document_id: int
    page: int
    x: float
    y: float
    kind: str
    text: str | None
    created_at: str


def _utc_now() -> str:
    """Marca de tiempo ISO-8601 en UTC (consistente con el resto del proyecto)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256(path: Path) -> str:
    """Calcula el SHA-256 de un archivo."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _kind_for_path(path: Path) -> str | None:
    """Determina el kind por extensión (ninguno si la extensión no es reconocida)."""
    suffix = path.suffix.lower()
    for kind, extensions in VALID_EXTENSIONS.items():
        if suffix in extensions:
            return kind
    return None


@dataclass(frozen=True)
class _AnnotationRow:
    """Fila interna para reconstruir una anotación con id conocido."""

    document_id: int
    page: int
    x: float
    y: float
    kind: str
    text: str | None
    created_at: str


def _annotation_from_row(
    annotation_id: int,
    row: _AnnotationRow,
) -> ElectronicAnnotation:
    """Construye la entidad a partir de una fila ya tipada (document_id, page, ...)."""
    return ElectronicAnnotation(
        id=annotation_id,
        document_id=row.document_id,
        page=row.page,
        x=row.x,
        y=row.y,
        kind=row.kind,
        text=row.text,
        created_at=row.created_at,
    )


class ElectronicsService:
    """Importa y administra documentos electrónicos y sus anotaciones."""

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
    # Importación
    # ------------------------------------------------------------------

    def import_document(self, source: str | Path, kind: str | None = None) -> ElectronicDocument:
        """Copia ``source`` al HDD y lo registra en la base de datos.

        Devuelve el documento importado. Lanza ``ValueError`` si el origen no
        es un archivo o si el tipo no es soportado. En modo limitado lanza
        ``RuntimeError`` sin crear directorios de respaldo.
        """
        source_path = Path(source)
        if not source_path.is_file():
            raise ValueError(f"El origen no es un archivo: {source}")

        resolved_kind = kind or _kind_for_path(source_path)
        if resolved_kind not in VALID_KINDS:
            raise ValueError(
                f"Tipo de documento no soportado: {source_path.suffix or '(sin extensión)'}"
            )

        if self._storage.limited_mode:
            raise RuntimeError(
                "Modo limitado: el HDD no está disponible, no se puede importar documentos."
            )

        dest_dir = self._storage.paths.electronics_dir
        if not dest_dir.is_dir():
            # El directorio debe existir por ensure_data_root; si no, fallar.
            raise RuntimeError(f"Directorio de electrónica no disponible en el HDD: {dest_dir}")

        destination = self._unique_path(dest_dir, source_path.name)
        part_path = destination.with_name(f"{destination.name}.part")
        try:
            # Copia atómica: escribir .part y renombrar solo al final.
            shutil.copyfile(source_path, part_path)
            digest = _sha256(part_path)
            size = part_path.stat().st_size
            part_path.rename(destination)
        except OSError:
            part_path.unlink(missing_ok=True)
            raise

        rel_path = destination.relative_to(self._storage.paths.data_root).as_posix()
        created_at = _utc_now()
        try:
            cursor = self._db.connection.execute(
                "INSERT INTO electronic_documents "
                "(kind, filename, rel_path, sha256, size_bytes, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    resolved_kind,
                    destination.name,
                    rel_path,
                    digest,
                    size,
                    created_at,
                ),
            )
            document_id = int(cursor.lastrowid or 0)
            self._db.connection.commit()
        except Exception:
            # Si el registro falla, no dejamos un huérfano en el HDD.
            destination.unlink(missing_ok=True)
            raise

        self._audit.log(
            "electronics.import",
            "ok",
            target=destination.name,
            details=(f"kind={resolved_kind} sha256={digest} size_bytes={size} rel_path={rel_path}"),
        )
        return ElectronicDocument(
            id=document_id,
            kind=resolved_kind,
            filename=destination.name,
            rel_path=rel_path,
            sha256=digest,
            size_bytes=size,
            created_at=created_at,
        )

    def _unique_path(self, directory: Path, name: str) -> Path:
        """Devuelve una ruta nueva en ``directory`` que no sobrescribe nada."""
        candidate = directory / name
        if not candidate.exists():
            return candidate
        stem = Path(name).stem
        suffix = Path(name).suffix
        while True:
            candidate = directory / f"{stem}_{uuid.uuid4().hex[:8]}{suffix}"
            if not candidate.exists():
                return candidate

    # ------------------------------------------------------------------
    # Listados y consultas
    # ------------------------------------------------------------------

    def list_documents(self) -> tuple[ElectronicDocument, ...]:
        """Lista todos los documentos importados, ordenados por creación."""
        rows = self._db.connection.execute(
            "SELECT id, kind, filename, rel_path, sha256, size_bytes, created_at "
            "FROM electronic_documents ORDER BY created_at DESC, id DESC"
        ).fetchall()
        return tuple(self._row_to_document(row) for row in rows)

    def get_document(self, document_id: int) -> ElectronicDocument | None:
        """Devuelve un documento por id o ``None`` si no existe."""
        row = self._db.connection.execute(
            "SELECT id, kind, filename, rel_path, sha256, size_bytes, created_at "
            "FROM electronic_documents WHERE id = ?",
            (document_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_document(row)

    def document_path(self, document: ElectronicDocument) -> Path | None:
        """Ruta absoluta del archivo si el documento sigue en el HDD.

        Valida que la ruta relativa no escape del data root.
        """
        data_root = self._storage.paths.data_root
        rel_path = Path(document.rel_path)
        if rel_path.is_absolute() or ".." in rel_path.parts:
            return None
        path = (data_root / rel_path).resolve()
        try:
            path.relative_to(data_root.resolve())
        except ValueError:
            return None
        return path if path.is_file() else None

    def delete_document(self, document_id: int) -> bool:
        """Elimina el documento y sus anotaciones (ON DELETE CASCADE).

        Devuelve False si el documento no existe o si está en modo limitado.
        En modo limitado no se toca el HDD.
        """
        if self._storage.limited_mode:
            return False
        document = self.get_document(document_id)
        if document is None:
            return False

        path = self.document_path(document)
        if path is not None:
            try:
                path.unlink()
            except OSError:
                pass

        cursor = self._db.connection.execute(
            "DELETE FROM electronic_documents WHERE id = ?",
            (document_id,),
        )
        self._db.connection.commit()
        deleted = cursor.rowcount > 0
        if deleted:
            self._audit.log(
                "electronics.delete_document",
                "ok",
                target=document.filename,
                details=f"document_id={document_id}",
            )
        return deleted

    # ------------------------------------------------------------------
    # Anotaciones
    # ------------------------------------------------------------------

    def _validate_coordinate(self, value: float, label: str) -> float:
        """Valida una coordenada normalizada finita y dentro de 0..1."""
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{label} debe ser un número") from None
        if number != number or number in (float("inf"), float("-inf")):
            raise ValueError(f"{label} debe ser finito")
        if not 0.0 <= number <= 1.0:
            raise ValueError(f"{label} debe estar entre 0 y 1")
        return number

    def _validate_annotation_kind(self, kind: str) -> str:
        if kind not in VALID_ANNOTATION_KINDS:
            raise ValueError(
                f"kind de anotación no válido: {kind!r} "
                f"(permitidos: {sorted(VALID_ANNOTATION_KINDS)})"
            )
        return kind

    def add_annotation(
        self,
        document_id: int,
        page: int,
        x: float,
        y: float,
        kind: str,
        text: str | None = None,
    ) -> ElectronicAnnotation:
        """Registra una anotación (marker/note) en la página indicada.

        Lanza ``ValueError`` si la coordenada no es finita y en 0..1, si el
        kind no es válido o si el documento no existe. Lanza
        ``RuntimeError`` si el modo limitado impide persistir.
        """
        if self._storage.limited_mode:
            raise RuntimeError(
                "Modo limitado: el HDD no está disponible, no se pueden crear anotaciones."
            )
        x_value = self._validate_coordinate(x, "x")
        y_value = self._validate_coordinate(y, "y")
        self._validate_annotation_kind(kind)
        page_value = int(page)
        if page_value != page:
            raise ValueError("page debe ser un entero")

        document = self.get_document(document_id)
        if document is None:
            raise ValueError(f"No existe el documento {document_id}")

        text_value: str | None = None if text is None else str(text)
        created_at = _utc_now()
        cursor = self._db.connection.execute(
            "INSERT INTO electronic_annotations "
            "(document_id, page, x, y, kind, text, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                document_id,
                page_value,
                x_value,
                y_value,
                kind,
                text_value,
                created_at,
            ),
        )
        self._db.connection.commit()
        annotation = self.get_annotation(int(cursor.lastrowid or 0))
        if annotation is None:
            raise RuntimeError("No se pudo leer la anotación recién creada")
        self._audit.log(
            "electronics.add_annotation",
            "ok",
            target=document.filename,
            details=(
                f"annotation_id={annotation.id} page={page_value} "
                f"kind={kind} x={x_value} y={y_value}"
            ),
        )
        return annotation

    def list_annotations(self, document_id: int, page: int) -> tuple[ElectronicAnnotation, ...]:
        """Lista las anotaciones de un documento y página."""
        rows = self._db.connection.execute(
            "SELECT id, document_id, page, x, y, kind, text, created_at "
            "FROM electronic_annotations WHERE document_id = ? AND page = ? "
            "ORDER BY id ASC",
            (document_id, int(page)),
        ).fetchall()
        return tuple(
            _annotation_from_row(
                int(row["id"]),
                _AnnotationRow(
                    document_id=int(row["document_id"]),
                    page=int(row["page"]),
                    x=float(row["x"]),
                    y=float(row["y"]),
                    kind=str(row["kind"]),
                    text=row["text"],
                    created_at=str(row["created_at"]),
                ),
            )
            for row in rows
        )

    def list_all_annotations(self, document_id: int) -> tuple[ElectronicAnnotation, ...]:
        """Lista todas las anotaciones de un documento, todas las páginas."""
        rows = self._db.connection.execute(
            "SELECT id, document_id, page, x, y, kind, text, created_at "
            "FROM electronic_annotations WHERE document_id = ? ORDER BY id ASC",
            (document_id,),
        ).fetchall()
        return tuple(
            _annotation_from_row(
                int(row["id"]),
                _AnnotationRow(
                    document_id=int(row["document_id"]),
                    page=int(row["page"]),
                    x=float(row["x"]),
                    y=float(row["y"]),
                    kind=str(row["kind"]),
                    text=row["text"],
                    created_at=str(row["created_at"]),
                ),
            )
            for row in rows
        )

    def update_annotation(
        self,
        annotation_id: int,
        *,
        x: float | None = None,
        y: float | None = None,
        text: str | None = None,
        kind: str | None = None,
    ) -> ElectronicAnnotation | None:
        """Actualiza campos opcionales de una anotación y la devuelve."""
        if self._storage.limited_mode:
            return None
        row = self._db.connection.execute(
            "SELECT id, document_id, page, x, y, kind, text, created_at "
            "FROM electronic_annotations WHERE id = ?",
            (annotation_id,),
        ).fetchone()
        if row is None:
            return None

        current_x = float(row["x"])
        current_y = float(row["y"])
        current_text: str | None = row["text"]
        current_kind: str = row["kind"]
        document_row = self.get_document(int(row["document_id"]))
        new_x = self._validate_coordinate(current_x if x is None else x, "x")
        new_y = self._validate_coordinate(current_y if y is None else y, "y")
        new_kind = self._validate_annotation_kind(current_kind if kind is None else kind)
        new_text: str | None = current_text if text is None else str(text)

        self._db.connection.execute(
            "UPDATE electronic_annotations SET x = ?, y = ?, kind = ?, text = ? WHERE id = ?",
            (new_x, new_y, new_kind, new_text, annotation_id),
        )
        self._db.connection.commit()
        updated = self.get_annotation(annotation_id)
        if updated is not None:
            self._audit.log(
                "electronics.update_annotation",
                "ok",
                target=document_row.filename if document_row else None,
                details=f"annotation_id={annotation_id} kind={new_kind}",
            )
        return updated

    def get_annotation(self, annotation_id: int) -> ElectronicAnnotation | None:
        """Devuelve una anotación por id o ``None``."""
        row = self._db.connection.execute(
            "SELECT id, document_id, page, x, y, kind, text, created_at "
            "FROM electronic_annotations WHERE id = ?",
            (annotation_id,),
        ).fetchone()
        if row is None:
            return None
        return _annotation_from_row(
            int(row["id"]),
            _AnnotationRow(
                document_id=int(row["document_id"]),
                page=int(row["page"]),
                x=float(row["x"]),
                y=float(row["y"]),
                kind=str(row["kind"]),
                text=row["text"],
                created_at=str(row["created_at"]),
            ),
        )

    def delete_annotation(self, annotation_id: int) -> bool:
        """Elimina una anotación por id y devuelve True si existía."""
        if self._storage.limited_mode:
            return False
        row = self._db.connection.execute(
            "SELECT document_id FROM electronic_annotations WHERE id = ?",
            (annotation_id,),
        ).fetchone()
        if row is None:
            return False
        document_id = int(row["document_id"])
        cursor = self._db.connection.execute(
            "DELETE FROM electronic_annotations WHERE id = ?",
            (annotation_id,),
        )
        self._db.connection.commit()
        if cursor.rowcount > 0:
            document = self.get_document(document_id)
            self._audit.log(
                "electronics.delete_annotation",
                "ok",
                target=document.filename if document else None,
                details=f"annotation_id={annotation_id}",
            )
        return cursor.rowcount > 0

    # ------------------------------------------------------------------
    # Utilidades internas
    # ------------------------------------------------------------------

    def _row_to_document(self, row: sqlite3.Row) -> ElectronicDocument:
        return ElectronicDocument(
            id=int(row["id"]),
            kind=str(row["kind"]),
            filename=str(row["filename"]),
            rel_path=str(row["rel_path"]),
            sha256=str(row["sha256"]),
            size_bytes=int(row["size_bytes"]),
            created_at=str(row["created_at"]),
        )
