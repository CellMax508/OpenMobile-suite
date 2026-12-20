"""Demo reproducible de OpenMobile Suite (ETAPA 10).

Ejercita flujos reales sin hardware y sin tocar la DB real:
- arranque normal y limitado (StorageManager)
- importar PDF / imagen / Gerber de prueba (ElectronicsService)
- marcador persistido (electronic_annotations)
- CRM: cliente, equipo, orden de trabajo, ítem (ServiceCenterService)
- exportar CSV y PDF de orden de trabajo

Lee OPENMOBILE_DATA_ROOT, OPENMOBILE_LOCAL_SHARE y OPENMOBILE_DEMO_ROOT del
entorno. Por defecto usa un directorio temporal del sistema.
"""

from __future__ import annotations

import argparse
import io
import os
import sys
import tempfile
from pathlib import Path

# Asegurar que el paquete openmobile sea importable desde cualquier cwd.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.storage import StorageManager
from openmobile.services.audit_service import AuditService
from openmobile.services.electronics_service import ElectronicsService
from openmobile.services.service_center_service import ServiceCenterService

_DEFAULT_TMP = Path(
    os.environ.get("OPENMOBILE_DEMO_ROOT", Path(tempfile.gettempdir()) / "openmobile-suite-demo")
)


def make_test_pdf(path: Path) -> None:
    """Genera un PDF de una página válido (mínimo, sin librerías externas)."""
    content = (
        b"BT /F1 24 Tf 72 720 Td (OpenMobile Suite - PDF de prueba) Tj ET"
    )
    # Objetos del PDF con offsets calculados.
    obj_catalog = (
        b"<< /Type /Catalog /Pages 2 0 R >>"
    )
    obj_pages = (
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>"
    )
    obj_page = (
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
    )
    obj_font = (
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    )
    obj_content = (
        b"<< /Length %d >> stream\r\n" % len(content)
        + content
        + b"\r\nendstream"
    )

    objects = [obj_catalog, obj_pages, obj_page, obj_font, obj_content]
    offsets: list[int] = []
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    for i, obj in enumerate(objects, start=1):
        offsets.append(buf.tell())
        buf.write(f"{i} 0 obj\n".encode())
        buf.write(obj)
        buf.write(b"\nendobj\n")
    xref_offset = buf.tell()
    buf.write(b"xref\n")
    buf.write(f"0 {len(objects) + 1}\n".encode())
    buf.write(b"0000000000 65535 f \n")
    for off in offsets:
        buf.write(f"{off:010d} 00000 n \n".encode())
    buf.write(b"trailer\n")
    buf.write(f"<< /Size {len(objects) + 1} /Root 1 0 R >>\n".encode())
    buf.write(f"startxref\n{xref_offset}\n".encode())
    buf.write(b"%%EOF\n")
    path.write_bytes(buf.getvalue())


def make_test_png(path: Path) -> None:
    """Genera un PNG pequeño válido (1x1 rojo) usando solo stdlib."""
    import struct
    import zlib

    # PNG signature + IHDR + IDAT (1x1, rojo) + IEND.
    signature = b"\x89PNG\r\n\x1a\n"
    width, height = 1, 1
    raw = b"\x00\xff\x00\x00"  # filter + RGBA rojo
    compressed = zlib.compress(raw)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    ihdr_crc = zlib.crc32(b"IHDR" + ihdr) & 0xFFFFFFFF
    idat_crc = zlib.crc32(b"IDAT" + compressed) & 0xFFFFFFFF
    iend_crc = zlib.crc32(b"IEND") & 0xFFFFFFFF

    def chunk(btype: str, data: bytes, crc: int) -> bytes:
        return (
            struct.pack(">I", len(data))
            + btype.encode()
            + data
            + struct.pack(">I", crc)
        )

    png = (
        signature
        + chunk("IHDR", ihdr, ihdr_crc)
        + chunk("IDAT", compressed, idat_crc)
        + chunk("IEND", b"", iend_crc)
    )
    path.write_bytes(png)


def make_test_gerber(path: Path) -> None:
    """Genera un Gerber RS-274X mínimo válido."""
    gerber = (
        "%FSLAX25Y25*%\n"
        "%MOMM*%\n"
        "%ADD10C,0.5*%\n"
        "G01*\n"
        "X1000000Y1000000D02*\n"
        "X2000000Y2000000D01*\n"
        "M02*\n"
    )
    path.write_text(gerber, encoding="utf-8")


_QT_APP = None


def write_pdf(html: str, path: Path) -> None:
    """Genera un PDF real con QPdfWriter + QTextDocument (offscreen)."""
    global _QT_APP
    from PySide6.QtCore import QMarginsF
    from PySide6.QtGui import (
        QGuiApplication,
        QPageLayout,
        QPageSize,
        QPdfWriter,
        QTextDocument,
    )

    if QGuiApplication.instance() is None:
        _QT_APP = QGuiApplication(sys.argv[:1])
    writer = QPdfWriter(str(path))
    layout = writer.pageLayout()
    layout.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    layout.setOrientation(QPageLayout.Orientation.Portrait)
    layout.setMargins(QMarginsF(20, 20, 20, 20))
    writer.setPageLayout(layout)
    document = QTextDocument()
    document.setHtml(html)
    document.print_(writer)


def run_normal() -> None:
    data_root = Path(os.environ["OPENMOBILE_DATA_ROOT"])

    storage = StorageManager(data_root=data_root, cache_dir=_DEFAULT_TMP / "demo_cache")
    available = storage.check_storage()
    print(f"[normal] storage disponible={available}, limited={storage.limited_mode}")
    assert available, "modo normal esperaba almacenamiento disponible"
    storage.ensure_data_root()

    db = SQLiteAdapter(storage)
    db.connect()
    row = db.connection.execute(
        "SELECT value FROM meta WHERE key = 'schema_version'"
    ).fetchone()
    schema_version = int(row[0]) if row is not None else 0
    assert schema_version >= 7, f"SCHEMA_VERSION esperado >=7, obtuvo {schema_version}"
    print(f"[normal] DB abierta y migrada a schema v{schema_version}")

    audit = AuditService(db)

    # --- Electrónica: importar PDF, imagen y Gerber ---
    elec = ElectronicsService(storage, db, audit)
    test_files = _DEFAULT_TMP / "demo_files"
    test_files.mkdir(parents=True, exist_ok=True)
    pdf_path = test_files / "placa.pdf"
    png_path = test_files / "esquema.png"
    gbr_path = test_files / "capa.gbr"
    make_test_pdf(pdf_path)
    make_test_png(png_path)
    make_test_gerber(gbr_path)

    doc_pdf = elec.import_document(pdf_path, kind="pdf")
    doc_img = elec.import_document(png_path)  # kind se infiere por extensión
    doc_gbr = elec.import_document(gbr_path, kind="gerber")
    print(
        "[normal] documentos importados: pdf=%s img=%s gerber=%s"
        % (doc_pdf.id, doc_img.id, doc_gbr.id)
    )
    docs = elec.list_documents()
    assert len(docs) == 3, f"esperaba 3 documentos, obtuvo {len(docs)}"
    kinds = {d.kind for d in docs}
    assert kinds == {"pdf", "image", "gerber"}, kinds

    # --- Marcador persistido sobre el PDF ---
    ann = elec.add_annotation(
        document_id=doc_pdf.id,
        page=0,
        x=0.35,
        y=0.60,
        kind="marker",
        text="Revisar pista de alimentación",
    )
    print(f"[normal] marcador agregado: id={ann.id} page={ann.page} ({ann.x},{ann.y})")
    anns = elec.list_annotations(document_id=doc_pdf.id, page=0)
    assert any(a.id == ann.id for a in anns), "el marcador no se persistió"
    # Persistencia entre "sesiones": crear servicio nuevo y re-leer.
    elec2 = ElectronicsService(storage, db, audit)
    anns2 = elec2.list_annotations(document_id=doc_pdf.id, page=0)
    assert any(a.id == ann.id and a.text == "Revisar pista de alimentación" for a in anns2)
    print("[normal] marcador persistido verificado tras reinstanciar servicio")

    # --- CRM: cliente, equipo, orden, ítem ---
    crm = ServiceCenterService(storage, db, audit)
    client = crm.create_client(
        name="Juan Pérez",
        document="12345678-9",
        phone="2604-1234",
        email="juan@example.com",
    )
    equipment = crm.create_equipment(
        client_id=client.id,
        brand="Samsung",
        model="Galaxy S21",
        serial="SAM123456789",
        problem="No enciende",
        status="recibido",
    )
    order = crm.create_work_order(
        equipment_id=equipment.id,
        client_id=client.id,
        summary="Cambio de conector de carga",
        status="abierta",
    )
    item = crm.add_work_order_item(
        work_order_id=order.id,
        kind="repuesto",
        description="Cambio de conector de carga",
        quantity=1,
        unit_price=8500.00,
    )
    detail = crm.get_work_order_detail(order.id)
    assert detail is not None and len(detail.items) == 1
    assert detail.total == 8500.00
    print(
        "[normal] CRM: cliente=%s equipo=%s orden=%s ítem=%s total=%.2f"
        % (client.id, equipment.id, order.id, item.id, detail.total)
    )

    # --- Exportar CSV y PDF de la orden ---
    export_dir = storage.paths.export_dir
    export_dir.mkdir(parents=True, exist_ok=True)
    csv_path = export_dir / f"orden_{order.id}.csv"
    pdf_path_out = export_dir / f"orden_{order.id}.pdf"
    csv_path.write_text(crm.build_order_report_csv(detail), encoding="utf-8")
    write_pdf(crm.build_order_report_html(detail), pdf_path_out)
    assert csv_path.exists() and csv_path.stat().st_size > 0
    pdf_bytes = pdf_path_out.read_bytes()
    assert pdf_bytes.startswith(b"%PDF-") and len(pdf_bytes) > 100
    print(
        f"[normal] export CSV={csv_path.name} PDF={pdf_path_out.name} ({len(pdf_bytes)} bytes)"
    )

    db.close()
    print("[normal] OK")


def run_limited() -> None:
    data_root = Path(os.environ.get("OPENMOBILE_DATA_ROOT", _DEFAULT_TMP / "no_such_mount" / "x"))
    storage = StorageManager(data_root=data_root, cache_dir=_DEFAULT_TMP / "demo_cache_limited")
    available = storage.check_storage()
    print(f"[limitado] storage disponible={available}, limited={storage.limited_mode}")
    assert storage.limited_mode, "modo limitado esperaba limited_mode=True"
    assert not available
    # Nunca crear data root dentro de `/`
    assert not str(storage.paths.data_root).startswith("/data_root"), storage.paths.data_root
    print("[limitado] OK (sin crear directorios bajo `/`)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Demo reproducible de OpenMobile Suite")
    parser.add_argument("--mode", choices=["normal", "limited"], default="normal")
    args = parser.parse_args()

    if args.mode == "normal":
        run_normal()
    else:
        run_limited()
    return 0


if __name__ == "__main__":
    sys.exit(main())
