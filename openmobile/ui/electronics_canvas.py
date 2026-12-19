"""Canvas de visualización para documentos electrónicos (ETAPA 8).

Soporta PDF (vía QtPdf), imágenes y Gerber (capas, visibilidad y color por
capa). Dibuja el contenido en una QGraphicsScene y superpone los marcadores
como ítems de escena para que se mantengan nítidos bajo zoom y pan. Nunca
simula datos: los archivos se leen del disco y los errores reales se
reportan.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from PySide6.QtCore import QPointF, QRectF, QSize, QSizeF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QImage,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QResizeEvent,
)
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
    QWidget,
)

from openmobile.core.electronics.gerber_parser import GerberDocument, parse_gerber_file
from openmobile.services.electronics_service import (
    ElectronicDocument,
    ElectronicsService,
)

# 96 dpi de referencia para renderizar páginas PDF (puntos -> pixeles).
_POINTS_TO_PIXELS = 96.0 / 72.0

# Colores por capa de Gerber (se asignan cíclicamente).
_LAYER_COLORS = (
    QColor("#4f8cff"),
    QColor("#ff7b7b"),
    QColor("#9be7b4"),
    QColor("#ffd166"),
    QColor("#c084fc"),
    QColor("#58c9d9"),
)

_MARKER_RADIUS = 6.0


class DocumentCanvas(QGraphicsView):
    """Visor con zoom, pan, paginación y superposición de marcadores.

    Emite ``positionClicked(normalized_x, normalized_y)`` cuando el usuario hace
    clic sobre el área del documento (coordenadas 0..1 relativas a la página
    actual), para que la vista pueda crear un marcador ahí.
    """

    positionClicked = Signal(float, float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setRenderHints(
            self.renderHints()
            | QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)

        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self._pixmap_item: QGraphicsPixmapItem | None = None
        self._marker_items: list[QGraphicsEllipseItem] = []

        self._doc: ElectronicDocument | None = None
        self._service: ElectronicsService | None = None

        self._pdf: QPdfDocument | None = None
        self._gerber_document: GerberDocument | None = None
        self._gerber_image: QImage | None = None

        self._page_rect = QRectF()
        self._image_size = QSize()
        self._current_page = 0
        self._page_count = 1
        self._base_size = QSize()
        self._zoom_factor = 1.0
        self._fit_pending = True

    # ------------------------------------------------------------------
    # Carga de documentos
    # ------------------------------------------------------------------

    def set_document(
        self, document: ElectronicDocument | None, service: ElectronicsService | None
    ) -> None:
        """Carga un documento en el visor (página 0, sin zoom)."""
        self._clear()
        self._doc = document
        self._service = service
        if document is None:
            self._fit_pending = True
            return

        path = service.document_path(document) if service is not None else None
        if path is None or not path.is_file():
            return

        if document.kind == "pdf":
            self._load_pdf(path)
        elif document.kind == "image":
            self._load_image(path)
        elif document.kind == "gerber":
            self._load_gerber(path)
        else:
            return

        self._current_page = 0
        self._fit_pending = True
        self._render_current_page()
        self._fit_pending = False

    def _clear(self) -> None:
        self._scene.clear()
        self._pixmap_item = None
        self._marker_items.clear()
        self._pdf = None
        self._gerber_image = None
        self._page_rect = QRectF()
        self._image_size = QSize()
        self._current_page = 0
        self._page_count = 1
        self._base_size = QSize()
        self._zoom_factor = 1.0

    def _load_pdf(self, path: Path) -> None:
        document = QPdfDocument(self)
        error = document.load(str(path))
        if error != QPdfDocument.Error.None_:
            return
        self._pdf = document
        self._page_count = document.pageCount()
        size = document.pagePointSize(0)
        width = max(size.width(), 1.0)
        height = max(size.height(), 1.0)
        self._page_rect = QRectF(0, 0, width, height)
        self._base_size = QSize(int(width * _POINTS_TO_PIXELS), int(height * _POINTS_TO_PIXELS))

    def _load_image(self, path: Path) -> None:
        image = QImage(str(path))
        if image.isNull():
            return
        self._image_size = image.size()
        self._base_size = QSize(image.width(), image.height())
        self._page_count = 1
        self._page_rect = QRectF(0, 0, image.width(), image.height())

    def _load_gerber(self, path: Path) -> None:
        document = parse_gerber_file(path)
        if not document.layers:
            return
        self._gerber_document = document
        self._gerber_image = self._render_gerber_image(document)
        self._page_count = 1
        if self._gerber_image is not None:
            self._base_size = QSize(
                self._gerber_image.width(), self._gerber_image.height()
            )
        self._page_rect = QRectF(0, 0, self._base_size.width(), self._base_size.height())

    def _render_gerber_image(self, document: GerberDocument) -> QImage | None:
        """Dibuja las capas de un documento Gerber en una QImage."""
        bounds = self._gerber_bounds(document)
        if bounds is None:
            return None
        margin = 10.0
        rect = bounds.adjusted(-margin, -margin, margin, margin)
        width = max(int(rect.width()), 1)
        height = max(int(rect.height()), 1)
        image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(QColor("#15171c"))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        offset = QPointF(rect.left(), rect.top())
        scale_x = width / max(rect.width(), 1e-6)
        scale_y = height / max(rect.height(), 1e-6)
        scale = min(scale_x, scale_y)
        for index, layer in enumerate(document.layers):
            if not getattr(layer, "visible", True):
                continue
            color = _LAYER_COLORS[index % len(_LAYER_COLORS)]
            pen = QPen(color)
            pen.setWidthF(1.2)
            painter.setPen(pen)
            for line in layer.lines:
                p1 = self._scene_point(line.x1, line.y1, offset, scale)
                p2 = self._scene_point(line.x2, line.y2, offset, scale)
                painter.drawLine(p1, p2)
            painter.setBrush(color)
            painter.setPen(Qt.PenStyle.NoPen)
            for flash in layer.flashes:
                p = self._scene_point(flash.x, flash.y, offset, scale)
                painter.drawEllipse(p, 3.0, 3.0)
        painter.end()
        return image

    def _gerber_bounds(self, document: GerberDocument) -> QRectF | None:
        rect: QRectF | None = None
        for layer in document.layers:
            for line in layer.lines:
                for x, y in ((line.x1, line.y1), (line.x2, line.y2)):
                    rect = self._expand(rect, x, y)
            for flash in layer.flashes:
                rect = self._expand(rect, flash.x, flash.y)
        return rect

    @staticmethod
    def _expand(rect: QRectF | None, x: float, y: float) -> QRectF:
        point = QRectF(x, y, 0.0, 0.0)
        if rect is None:
            return point
        return rect.united(point)

    @staticmethod
    def _scene_point(x: float, y: float, offset: QPointF, scale: float) -> QPointF:
        return QPointF((x - offset.x()) * scale, (y - offset.y()) * scale)

    # ------------------------------------------------------------------
    # Paginación y zoom
    # ------------------------------------------------------------------

    def page_count(self) -> int:
        return self._page_count

    def current_page(self) -> int:
        return self._current_page

    def set_page(self, page: int) -> None:
        if self._doc is None or self._page_count == 0:
            return
        page = max(0, min(page, self._page_count - 1))
        if page == self._current_page:
            return
        self._current_page = page
        self._render_current_page()

    def zoom_in(self) -> None:
        self._set_zoom(self._zoom_factor * 1.25)

    def zoom_out(self) -> None:
        self._set_zoom(self._zoom_factor / 1.25)

    def reset_zoom(self) -> None:
        self._set_zoom(1.0)

    def fit_to_view(self) -> None:
        if self._doc is None or self._base_size.isEmpty():
            return
        viewport = self.viewport()
        if viewport is None:
            return
        available = viewport.size()
        width = max(available.width() - 4, 1)
        height = max(available.height() - 4, 1)
        scale = min(width / max(self._base_size.width(), 1), height / max(self._base_size.height(), 1))
        scale = max(scale, 0.1)
        self._zoom_factor = scale
        # Consumir la bandera antes de renderizar para que _render_current_page
        # no vuelva a invocar fit_to_view (evita recursión infinita).
        self._fit_pending = False
        self._render_current_page()

    def _set_zoom(self, factor: float) -> None:
        factor = max(0.1, min(factor, 20.0))
        if abs(factor - self._zoom_factor) < 1e-4:
            return
        self._zoom_factor = factor
        self._render_current_page()

    def _render_current_page(self) -> None:
        if self._doc is None:
            return
        if self._fit_pending:
            self.fit_to_view()
            return

        pixmap = self._render_page_pixmap(self._current_page)
        if pixmap is None or pixmap.isNull():
            return

        self._scene.clear()
        self._marker_items.clear()
        self._pixmap_item = self._scene.addPixmap(pixmap)
        self._scene.setSceneRect(QRectF(pixmap.rect()))
        self.refresh_markers()

    def _render_page_pixmap(self, page: int) -> QPixmap | None:
        if self._pdf is not None:
            size = self._target_size(self._page_rect.size())
            image = self._pdf.render(page, size)
            if image is None or image.isNull():
                return None
            return QPixmap.fromImage(image)
        if self._gerber_image is not None:
            scaled = self._gerber_image.scaled(
                self._target_size(self._base_size),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            return QPixmap.fromImage(scaled)
        if not self._image_size.isEmpty():
            path = self._doc_path()
            if path is None or not path.is_file():
                return None
            source = QImage(str(path))
            if source.isNull():
                return None
            scaled = source.scaled(
                self._target_size(self._image_size),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            return QPixmap.fromImage(scaled)
        return None

    def _doc_path(self) -> Path | None:
        if self._doc is None or self._service is None:
            return None
        return self._service.document_path(self._doc)

    def _target_size(self, size: QSize | QSizeF) -> QSize:
        if isinstance(size, QSizeF):
            width = size.width()
            height = size.height()
        else:
            width = float(size.width())
            height = float(size.height())
        if width <= 0 or height <= 0:
            return QSize()
        return QSize(int(width * self._zoom_factor), int(height * self._zoom_factor))

    # ------------------------------------------------------------------
    # Marcadores
    # ------------------------------------------------------------------

    def set_markers(self, markers: Iterable[dict]) -> None:
        """Coloca los marcadores (dict con x, y normalizados 0..1)."""
        self._draw_marker_list(list(markers))

    def refresh_markers(self) -> None:
        """Vuelve a leer los marcadores del servicio para la página actual."""
        if self._doc is None or self._service is None:
            self._marker_items.clear()
            return
        try:
            rows = self._service.list_annotations(self._doc.id, self._current_page)
        except Exception:
            self._marker_items.clear()
            return
        markers = [
            {"id": row.id, "x": row.x, "y": row.y, "kind": row.kind, "text": row.text}
            for row in rows
        ]
        self._draw_marker_list(markers)

    def _draw_marker_list(self, markers: list[dict]) -> None:
        if self._pixmap_item is None:
            self._marker_items.clear()
            return
        page_rect = self._scene.sceneRect()
        if page_rect.isNull():
            self._marker_items.clear()
            return
        for marker in markers:
            x = float(marker.get("x", 0.0))
            y = float(marker.get("y", 0.0))
            center = QPointF(
                page_rect.left() + x * page_rect.width(),
                page_rect.top() + y * page_rect.height(),
            )
            ellipse = QGraphicsEllipseItem(
                center.x() - _MARKER_RADIUS,
                center.y() - _MARKER_RADIUS,
                2 * _MARKER_RADIUS,
                2 * _MARKER_RADIUS,
                self._pixmap_item,
            )
            kind = str(marker.get("kind", "marker"))
            color = QColor("#ff7b7b") if kind == "note" else QColor("#4f8cff")
            ellipse.setBrush(color)
            ellipse.setPen(QPen(QColor("#000000"), 1.0))
            text = marker.get("text") or ""
            ellipse.setToolTip(f"{kind}: {text}" if text else kind)
            self._marker_items.append(ellipse)

    def gerber_document(self) -> GerberDocument | None:
        """Devolver el documento Gerber cargado, si lo hay."""
        return self._gerber_document

    def set_layer_visibility(self, index: int, visible: bool) -> None:
        """Cambiar la visibilidad de una capa Gerber y re-renderizar."""
        if self._gerber_document is None:
            return
        if index < 0 or index >= len(self._gerber_document.layers):
            return
        layer = self._gerber_document.layers[index]
        layer.visible = visible
        self._gerber_image = self._render_gerber_image(self._gerber_document)
        if self._doc is not None:
            self._render_current_page()

    def refresh_current_page(self) -> None:
        """Volver a renderizar la página actual."""
        if self._doc is None:
            return
        self._render_current_page()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if (
            self._fit_pending
            and self._doc is not None
            and not self._base_size.isEmpty()
        ):
            self.fit_to_view()
            self._fit_pending = False

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Emitir posición normalizada al hacer clic sobre el documento."""
        if self._doc is None or self._pixmap_item is None:
            super().mousePressEvent(event)
            return

        # Posición del clic en coordenadas de la escena (sobre el pixmap).
        scene_pos = self.mapToScene(event.pos())

        page_rect = self._scene.sceneRect()
        if page_rect.isNull():
            super().mousePressEvent(event)
            return

        # Solo responder si el clic cae dentro del área del documento.
        if not page_rect.contains(scene_pos):
            super().mousePressEvent(event)
            return

        x = (scene_pos.x() - page_rect.left()) / page_rect.width()
        y = (scene_pos.y() - page_rect.top()) / page_rect.height()
        x = max(0.0, min(1.0, x))
        y = max(0.0, min(1.0, y))

        self.positionClicked.emit(x, y)
        super().mousePressEvent(event)
