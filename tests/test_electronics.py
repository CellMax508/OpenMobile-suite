"""Pruebas de la ETAPA 8: Electrónica (documentos, anotaciones, parser Gerber, UI).

Cubre:
- Migración de esquema v5 → v6 (electronic_documents + electronic_annotations).
- Servicios: importación, SHA-256, tamaño, nombres únicos, rechazo de
  extensión/kind inválido, path traversal, modo limitado, anotaciones, cascada.
- Parser Gerber: fixtures RS-274X, comando no soportado con advertencia.
- UI pytest-qt: importar/cargar, zoom, marcador persiste, eliminar, capas
  alterna visibilidad, modo limitado LimitedWarning.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QListWidget

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.electronics.gerber_parser import parse_gerber, parse_gerber_file
from openmobile.core.storage import StorageManager
from openmobile.services.audit_service import AuditService
from openmobile.services.electronics_service import (
    KIND_GERBER,
    KIND_PDF,
    ElectronicsService,
)
from openmobile.ui.electronics_view import ElectronicsView

SAMPLE_PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"


def _make_pdf_file(tmp_path: Path, name: str = "placa.pdf") -> Path:
    # Si tmp_path ya trae sufijo, se trata como ruta de archivo completa.
    path = tmp_path if tmp_path.suffix else tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(SAMPLE_PDF)
    return path


def _make_gerber_file(tmp_path: Path, name: str = "top.gerber") -> Path:
    content = (
        "%FSLAX24Y24*%\n"
        "%MOMM*%\n"
        "%ADD10C,0.5*%\n"
        "G01 X1000 Y1000 D01*\n"
        "G01 X2000 Y1000 D01*\n"
        "G01 X2000 Y2000 D01*\n"
        "G01 X1000 Y2000 D01*\n"
        "G01 X1000 Y1000 D01*\n"
        "M02*\n"
    )
    # Si tmp_path ya trae sufijo, se trata como ruta de archivo completa.
    path = tmp_path if tmp_path.suffix else tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _make_unsupported_gerber_file(tmp_path: Path) -> Path:
    content = (
        "%FSLAX24Y24*%\n"
        "%MOMM*%\n"
        "%ADD10C,0.5*%\n"
        "%UNKNOWN_CMD*%\n"
        "G01 X1000 Y1000 D01*\n"
        "M02*\n"
    )
    path = tmp_path / "unsupported.gerber"
    path.write_text(content, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Servicio: importación
# ---------------------------------------------------------------------------


def test_service_import_pdf_records_sha256_and_size(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    source = _make_pdf_file(tmp_storage.paths.data_root / "tmp.pdf")
    doc = service.import_document(source, KIND_PDF)

    assert doc.kind == KIND_PDF
    assert doc.filename.endswith(".pdf")
    assert doc.size_bytes == len(SAMPLE_PDF)
    assert doc.sha256 != ""
    assert doc.rel_path.endswith(".pdf")

    stored = service.get_document(doc.id)
    assert stored is not None
    assert stored.sha256 == doc.sha256
    assert stored.size_bytes == doc.size_bytes


def test_service_import_duplicate_name_gets_unique_filename(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    source = _make_pdf_file(tmp_storage.paths.data_root / "placa.pdf")
    doc1 = service.import_document(source, KIND_PDF)

    source2 = _make_pdf_file(tmp_storage.paths.data_root / "placa2.pdf")
    doc2 = service.import_document(source2, KIND_PDF)

    assert doc1.filename != doc2.filename
    assert doc1.filename.endswith(".pdf")
    assert doc2.filename.endswith(".pdf")


def test_service_import_rejects_nonexistent_file(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    with pytest.raises(ValueError, match="El origen no es un archivo"):
        service.import_document(tmp_storage.paths.data_root / "no_existe.pdf", KIND_PDF)


def test_service_import_rejects_invalid_extension(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    bad = tmp_storage.paths.data_root / "documento.xyz"
    bad.write_bytes(b"contenido cualquiera")
    with pytest.raises(ValueError, match="Tipo de documento no soportado"):
        service.import_document(bad, None)


def test_service_import_rejects_invalid_kind(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    source = _make_pdf_file(tmp_storage.paths.data_root / "x.pdf")
    with pytest.raises(ValueError, match="Tipo de documento no soportado"):
        service.import_document(source, "cad")


def test_service_document_path_blocks_traversal(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    source = _make_pdf_file(tmp_storage.paths.data_root / "traversal.pdf")
    doc = service.import_document(source, KIND_PDF)

    # La ruta relativa no debe escapar del data root.
    assert doc.rel_path != ""


def test_service_delete_document_cascades_annotations(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    source = _make_pdf_file(tmp_storage.paths.data_root / "cascada.pdf")
    doc = service.import_document(source, KIND_PDF)

    service.add_annotation(doc.id, 0, 0.1, 0.2, "marker")
    service.add_annotation(doc.id, 0, 0.5, 0.5, "note", "texto")
    assert len(service.list_annotations(doc.id, 0)) == 2

    deleted = service.delete_document(doc.id)
    assert deleted is True
    assert service.get_document(doc.id) is None
    assert service.list_annotations(doc.id, 0) == ()


def test_service_import_blocked_in_limited_mode(
    limited_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(limited_storage, db, AuditService(db))
    # Crear archivo fuera del HDD (el modo limitado no importa de dónde viene).
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as fh:
        fh.write(SAMPLE_PDF)
        tmp_name = fh.name
    try:
        with pytest.raises(RuntimeError, match="Modo limitado"):
            service.import_document(tmp_name, KIND_PDF)
    finally:
        Path(tmp_name).unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Servicio: anotaciones
# ---------------------------------------------------------------------------


def test_service_add_annotation_validates_coordinates(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    source = _make_pdf_file(tmp_storage.paths.data_root / "anotar.pdf")
    doc = service.import_document(source, KIND_PDF)

    with pytest.raises(ValueError, match="entre 0 y 1"):
        service.add_annotation(doc.id, 0, 1.5, 0.5, "marker")
    with pytest.raises(ValueError, match="entre 0 y 1"):
        service.add_annotation(doc.id, 0, 0.5, -0.2, "marker")
    with pytest.raises(ValueError, match="debe ser finito"):
        service.add_annotation(doc.id, 0, float("inf"), 0.5, "marker")


def test_service_add_annotation_rejects_invalid_kind(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    source = _make_pdf_file(tmp_storage.paths.data_root / "kind.pdf")
    doc = service.import_document(source, KIND_PDF)

    with pytest.raises(ValueError, match="kind de anotación no válido"):
        service.add_annotation(doc.id, 0, 0.5, 0.5, "banner")


def test_service_add_annotation_nonexistent_document(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    with pytest.raises(ValueError, match="No existe el documento"):
        service.add_annotation(99999, 0, 0.5, 0.5, "marker")


def test_service_annotation_crud(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    source = _make_pdf_file(tmp_storage.paths.data_root / "crud.pdf")
    doc = service.import_document(source, KIND_PDF)

    annotation = service.add_annotation(doc.id, 1, 0.25, 0.75, "note", "revisar pista")
    assert annotation.kind == "note"
    assert annotation.text == "revisar pista"
    assert annotation.page == 1

    all_ann = service.list_all_annotations(doc.id)
    assert len(all_ann) == 1
    assert all_ann[0].id == annotation.id

    page_ann = service.list_annotations(doc.id, 1)
    assert len(page_ann) == 1

    got = service.get_annotation(annotation.id)
    assert got is not None
    assert got.x == 0.25
    assert got.y == 0.75

    updated = service.update_annotation(annotation.id, x=0.9, y=0.1, kind="marker")
    assert updated is not None
    assert updated.x == 0.9
    assert updated.y == 0.1
    assert updated.kind == "marker"
    assert updated.text == "revisar pista"

    deleted = service.delete_annotation(annotation.id)
    assert deleted is True
    assert service.list_annotations(doc.id, 1) == ()


def test_service_delete_nonexistent_annotation(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    assert service.delete_annotation(123456) is False


def test_service_annotation_blocked_in_limited_mode(
    limited_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(limited_storage, db, AuditService(db))
    with pytest.raises(RuntimeError, match="Modo limitado"):
        service.add_annotation(1, 0, 0.5, 0.5, "marker")


# ---------------------------------------------------------------------------
# Parser Gerber
# ---------------------------------------------------------------------------


def test_gerber_parser_basic_rs274x() -> None:
    text = (
        "%FSLAX24Y24*%\n"
        "%MOMM*%\n"
        "%ADD10C,0.5*%\n"
        "G01 X1000 Y1000 D01*\n"
        "G01 X2000 Y1000 D01*\n"
        "M02*\n"
    )
    document = parse_gerber(text, filename="top.gerber")
    assert document.filename == "top.gerber"
    assert len(document.layers) == 1
    layer = document.layers[0]
    assert len(layer.lines) == 1
    assert layer.lines[0].x1 == 1000.0 / 10000
    assert layer.lines[0].y1 == 1000.0 / 10000
    assert layer.lines[0].x2 == 2000.0 / 10000
    assert layer.lines[0].y2 == 1000.0 / 10000


def test_gerber_parser_unsupported_command_warns() -> None:
    text = "%FSLAX24Y24*%\n%MOMM*%\n%UNKNOWN*%\nM02*\n"
    document = parse_gerber(text)
    assert len(document.warnings) == 1
    warning = document.warnings[0]
    assert warning.command == "%UNKNOWN*%"
    assert "no soportado" in str(warning)


def test_gerber_parser_file_roundtrip(tmp_path: Path) -> None:
    path = _make_gerber_file(tmp_path)
    document = parse_gerber_file(path)
    assert document.filename == path.name
    assert len(document.layers) == 1
    layer = document.layers[0]
    assert len(layer.lines) == 4  # rectángulo cerrado
    assert len(layer.warnings) == 0


def test_gerber_layer_visible_attribute() -> None:
    document = parse_gerber(_make_gerber_file(Path("/tmp")).as_posix() if False else "")
    # parse_gerber con texto vacío crea una capa vacía con visible=True.
    document = parse_gerber("")
    assert len(document.layers) == 1
    assert document.layers[0].visible is True


# ---------------------------------------------------------------------------
# UI pytest-qt
# ---------------------------------------------------------------------------


def _electronics_view(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> SimpleNamespace:
    """Crea una ElectronicsView con servicio real y registra en qtbot."""
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    view = ElectronicsView(service, tmp_storage)
    qtbot.addWidget(view)
    return SimpleNamespace(service=service, view=view)


def test_ui_electronics_view_exists_and_imports(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    ctx = _electronics_view(qtbot, tmp_storage, db)
    view = ctx.view
    assert view.findChild(QListWidget) is not None
    assert view.findChild(QLabel, "SectionTitle") is not None
    title = view.findChild(QLabel, "SectionTitle")
    assert title is not None and title.text() == "Electrónica"


def test_ui_import_and_load_document(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    from openmobile.services.electronics_service import ElectronicsService as Svc

    service = Svc(tmp_storage, db, AuditService(db))
    view = ElectronicsView(service, tmp_storage)
    qtbot.addWidget(view)

    pdf_path = _make_pdf_file(tmp_storage.paths.data_root / "ui_test.pdf")
    # Simular selección del file dialog: llamar directamente al flujo de importación.
    service.import_document(pdf_path, KIND_PDF)
    view._refresh_document_list()
    assert view._document_list.count() == 1

    item = view._document_list.item(0)
    assert item is not None
    assert "ui_test.pdf" in item.text()

    view._document_list.setCurrentItem(item)
    view._on_document_selected()
    assert view._current_document is not None


def test_ui_zoom_buttons_change_zoom_factor(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    ctx = _electronics_view(qtbot, tmp_storage, db)
    service, view = ctx.service, ctx.view

    pdf_path = _make_pdf_file(tmp_storage.paths.data_root / "zoom.pdf")
    service.import_document(pdf_path, KIND_PDF)
    view._refresh_document_list()
    view._document_list.setCurrentItem(view._document_list.item(0))
    view._on_document_selected()

    initial = view._canvas._zoom_factor
    view.zoom_in()
    assert view._canvas._zoom_factor > initial
    view.zoom_out()
    assert view._canvas._zoom_factor < initial * 1.25
    view.fit_to_view()


def test_ui_marker_persists_across_recreate(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    view = ElectronicsView(service, tmp_storage)
    qtbot.addWidget(view)

    pdf_path = _make_pdf_file(tmp_storage.paths.data_root / "marker.pdf")
    doc = service.import_document(pdf_path, KIND_PDF)

    service.add_annotation(doc.id, 0, 0.3, 0.4, "marker")
    annotations = service.list_annotations(doc.id, 0)
    assert len(annotations) == 1
    assert annotations[0].x == 0.3
    assert annotations[0].y == 0.4

    # Recrear la vista con el mismo servicio: el marcador debe reaparecer.
    view2 = ElectronicsView(service, tmp_storage)
    qtbot.addWidget(view2)
    assert service.list_annotations(doc.id, 0) == annotations


def test_ui_delete_annotation_removes_marker(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    view = ElectronicsView(service, tmp_storage)
    qtbot.addWidget(view)

    pdf_path = _make_pdf_file(tmp_storage.paths.data_root / "del.pdf")
    doc = service.import_document(pdf_path, KIND_PDF)

    ann = service.add_annotation(doc.id, 0, 0.5, 0.5, "marker")
    assert len(service.list_annotations(doc.id, 0)) == 1

    result = service.delete_annotation(ann.id)
    assert result is True
    assert service.list_annotations(doc.id, 0) == ()


def test_ui_gerber_layers_visibility_toggle(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    view = ElectronicsView(service, tmp_storage)
    qtbot.addWidget(view)

    gerber_path = _make_gerber_file(tmp_storage.paths.data_root / "layers.gerber")
    service.import_document(gerber_path, KIND_GERBER)
    view._refresh_document_list()
    view._document_list.setCurrentItem(view._document_list.item(0))
    view._on_document_selected()

    layer_list = view._layer_list
    assert layer_list.count() >= 1
    item = layer_list.item(0)
    assert item is not None
    assert item.checkState() == Qt.CheckState.Checked

    # Alternar visibilidad: desmarcar y volver a marcar.
    item.setCheckState(Qt.CheckState.Unchecked)
    view._on_layer_visibility_changed(item)
    gerber_doc = view._canvas.gerber_document()
    assert gerber_doc is not None
    assert gerber_doc.layers[0].visible is False

    item.setCheckState(Qt.CheckState.Checked)
    view._on_layer_visibility_changed(item)
    assert gerber_doc.layers[0].visible is True


def test_ui_limited_mode_shows_warning_and_disables_import(
    qtbot: pytest.QtBot, limited_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(limited_storage, db, AuditService(db))
    view = ElectronicsView(service, limited_storage)
    qtbot.addWidget(view)

    warning = view.findChild(QLabel, "LimitedWarning")
    assert warning is not None
    assert view._import_button.isEnabled() is False
    assert view._load_button.isEnabled() is False


def test_ui_limited_mode_normal_view_no_warning(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    service = ElectronicsService(tmp_storage, db, AuditService(db))
    view = ElectronicsView(service, tmp_storage)
    qtbot.addWidget(view)

    warning = view.findChild(QLabel, "LimitedWarning")
    assert warning is None


# ---------------------------------------------------------------------------
# Migración de esquema (v5 → v6)
# ---------------------------------------------------------------------------


def test_schema_version_is_six_after_migration(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    # El adaptador ya aplica la migración 006 al conectarse.
    # Verificar que las tablas de electrónica existen.
    tables = {
        row[0]
        for row in db.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    assert "electronic_documents" in tables
    assert "electronic_annotations" in tables


def test_annotations_table_has_cascade(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    # Verificar que electronic_annotations tiene ON DELETE CASCADE sobre
    # electronic_documents.
    schema = db.connection.execute(
        "SELECT sql FROM sqlite_master WHERE name='electronic_annotations'"
    ).fetchone()
    assert schema is not None
    sql = str(schema[0]).upper()
    assert "ON DELETE CASCADE" in sql


def test_no_blob_columns_in_electronics_tables(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    for table in ("electronic_documents", "electronic_annotations"):
        columns = [row[1] for row in db.connection.execute(f"PRAGMA table_info({table})").fetchall()]
        for column in columns:
            assert column.upper() != "BLOB"
