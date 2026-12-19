from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QToolButton,
    QWidget,
)

from openmobile.core.storage import StorageManager
from openmobile.services.electronics_service import (
    KIND_GERBER,
    KIND_IMAGE,
    KIND_PDF,
    ElectronicAnnotation,
    ElectronicDocument,
    ElectronicsService,
)
from openmobile.ui.electronics_canvas import DocumentCanvas
from openmobile.ui.views import SectionView, _card

_ZOOM_STEP = 1.25
_MIN_ZOOM = 0.1
_MAX_ZOOM = 20.0

_LAYER_COLORS = (
    "#4f8cff",
    "#ff7b7b",
    "#9be7b4",
    "#ffd166",
    "#c084fc",
    "#58c9d9",
)


class ElectronicsView(SectionView):
    """Sección de Electrónica (ETAPA 8).

    Soporta:
    - Importar PDF, imágenes y archivos Gerber.
    - Visualizar con zoom, navegación de páginas (PDF).
    - Agregar/ver/eliminar marcadores/notas por página (coordenadas normalizadas 0..1).
    - Panel de capas para archivos Gerber (visibilidad y color).
    - Modo limitado con advertencia visible.
    """

    def __init__(
        self,
        service: ElectronicsService,
        storage: StorageManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Electrónica",
            "Visión de documentos PDF, imágenes y Gerber con anotaciones.",
            parent,
        )
        self._service = service
        self._storage = storage
        self._canvas = DocumentCanvas(self)
        self._canvas.setMinimumSize(QSize(600, 400))
        self._canvas.positionClicked.connect(self._on_canvas_clicked)

        # Estado de la vista
        self._current_document: ElectronicDocument | None = None
        self._limited_mode_warning_shown = False

        # ==================== Importación ====================
        import_card, import_layout = _card("Importar documento")
        self._kind_combo = QComboBox()
        self._kind_combo.addItems(["PDF", "Imagen", "Gerber"])
        self._import_button = QPushButton("Importar archivo...")
        self._import_button.setEnabled(True)
        self._import_button.clicked.connect(self._on_import_clicked)
        import_layout.addWidget(self._kind_combo)
        import_layout.addWidget(self._import_button)

        # ==================== Lista de documentos ====================
        document_card, document_layout = _card("Documento")
        self._document_list = QListWidget()
        document_layout.addWidget(self._document_list)
        self._load_button = QPushButton("Cargar")
        self._load_button.setEnabled(False)
        document_layout.addWidget(self._load_button)

        self._document_list.itemClicked.connect(self._on_document_selected)

        # ==================== Panel de capas (Gerber) ====================
        self._layer_card, layer_layout = _card("Capas (Gerber)")
        self._layer_list = QListWidget()
        layer_layout.addWidget(self._layer_list)
        # layer_card se guarda como atributo y se añade al layout principal
        # para que no sea recolectado por el GC (y con él, _layer_list).

        # ==================== Toolbar de zoom ====================
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 4)
        toolbar.setSpacing(4)
        self._zoom_in_button = QToolButton()
        self._zoom_in_button.setText("+")
        self._zoom_in_button.setToolTip("Acercar")
        self._zoom_in_button.clicked.connect(self.zoom_in)
        self._zoom_out_button = QToolButton()
        self._zoom_out_button.setText("−")
        self._zoom_out_button.setToolTip("Alejar")
        self._zoom_out_button.clicked.connect(self.zoom_out)
        self._fit_button = QToolButton()
        self._fit_button.setText("Ajustar")
        self._fit_button.setToolTip("Ajustar a la vista")
        self._fit_button.clicked.connect(self.fit_to_view)
        toolbar.addWidget(self._zoom_in_button)
        toolbar.addWidget(self._zoom_out_button)
        toolbar.addWidget(self._fit_button)
        toolbar.addStretch(1)
        self._zoom_label = QLabel("100 %")
        self._zoom_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        toolbar.addWidget(self._zoom_label)

        # ==================== Layout principal ====================
        main_layout = QHBoxLayout()
        main_layout.addWidget(self._canvas)
        main_layout.addWidget(self._layer_card)

        self.content.addWidget(import_card)
        self.content.addWidget(document_card)
        self.content.addLayout(toolbar)
        self.content.addLayout(main_layout)

        # ==================== Estado inicial ====================
        self._refresh_document_list()
        self._update_import_buttons_state()
        self._update_limited_mode_warning()

    # ------------------------------------------------------------------
    # Importar documento
    # ------------------------------------------------------------------

    def _on_import_clicked(self) -> None:
        """Abrir QFileDialog para importar un documento."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar documento electrónico",
            "",
            "PDF (*.pdf);;Imagenes (*.png *.jpg *.jpeg *.bmp *.gif);;"
            "Gerber (*.gerber *.gbr *.gtl *.gbl *.gtp *.gts *.gm1);;Todos (*.*)",
        )
        if not file_path:
            return

        # Determinar kind por combo
        selected_kind = self._kind_combo.currentText().lower()
        kind_map = {"pdf": KIND_PDF, "imagen": KIND_IMAGE, "gerber": KIND_GERBER}
        kind = kind_map.get(selected_kind)

        if self._storage.limited_mode:
            QMessageBox.information(
                self,
                "Modo limitado",
                "No se pueden importar documentos en modo limitado.",
            )
            return

        try:
            doc = self._service.import_document(file_path, kind)
        except (ValueError, RuntimeError) as e:
            QMessageBox.critical(self, "Error de importación", str(e))
            return

        self._refresh_document_list()
        self._select_document_by_id(doc.id)
        QMessageBox.information(
            self,
            "Importación exitosa",
            f"Documento importado: {doc.filename}",
        )

    def _select_document_by_id(self, document_id: int) -> None:
        """Seleccionar un documento en la lista por su ID."""
        for i in range(self._document_list.count()):
            item = self._document_list.item(i)
            if item is not None and getattr(item, "_doc_id", None) == document_id:
                self._document_list.setCurrentItem(item)
                break

    def _refresh_document_list(self) -> None:
        """Refrescar la lista de documentos desde el servicio."""
        try:
            documents = self._service.list_documents()
        except Exception:
            documents = ()

        self._document_list.clear()
        for doc in documents:
            item = QListWidgetItem(f"{doc.filename} ({doc.kind.upper()})")
            item._doc_id = doc.id  # type: ignore[attr-defined]
            self._document_list.addItem(item)

        has_documents = len(documents) > 0
        self._load_button.setEnabled(has_documents)

    def _on_document_selected(self) -> None:
        """Cargar el documento seleccionado en el canvas."""
        item = self._document_list.currentItem()
        if item is None:
            return

        document_id = item._doc_id  # type: ignore[attr-defined]
        document = self._service.get_document(document_id)
        if document is None:
            return

        self._current_document = document

        try:
            self._canvas.set_document(document, self._service)
        except Exception as e:
            QMessageBox.critical(self, "Error al cargar", f"No se pudo cargar el documento: {e}")
            return

        self._update_layer_panel(document)

    # ------------------------------------------------------------------
    # Zoom
    # ------------------------------------------------------------------

    def zoom_in(self) -> None:
        """Zoom in del canvas."""
        if self._current_document is None:
            return
        new_factor = min(self._canvas._zoom_factor * _ZOOM_STEP, _MAX_ZOOM)
        self._canvas._set_zoom(new_factor)
        self._update_zoom_label()

    def zoom_out(self) -> None:
        """Zoom out del canvas."""
        if self._current_document is None:
            return
        new_factor = max(self._canvas._zoom_factor / _ZOOM_STEP, _MIN_ZOOM)
        self._canvas._set_zoom(new_factor)
        self._update_zoom_label()

    def fit_to_view(self) -> None:
        """Ajustar vista al canvas."""
        if self._current_document is None:
            return
        self._canvas.fit_to_view()
        self._update_zoom_label()

    def _update_zoom_label(self) -> None:
        """Actualizar etiqueta de porcentaje de zoom."""
        percent = int(round(self._canvas._zoom_factor * 100))
        self._zoom_label.setText(f"{percent} %")

    # ------------------------------------------------------------------
    # Panel de capas (Gerber)
    # ------------------------------------------------------------------

    def _update_layer_panel(self, document: ElectronicDocument | None) -> None:
        """Rellenar el panel de capas con las capas del documento Gerber."""
        if document is None or document.kind != KIND_GERBER:
            self._layer_list.clear()
            return

        self._layer_list.clear()

        # El canvas ya renderizó el gerber; reconstruimos la lista de capas
        # desde el parser vía el documento cargado en el canvas.
        gerber_image = self._canvas.gerber_document()
        if gerber_image is None:
            return

        for index, layer in enumerate(gerber_image.layers):
            color = _LAYER_COLORS[index % len(_LAYER_COLORS)]
            item = QListWidgetItem(layer.name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if getattr(layer, "visible", True) else Qt.CheckState.Unchecked
            )
            item.setForeground(self._qcolor(color))
            item._layer_index = index  # type: ignore[attr-defined]
            self._layer_list.addItem(item)

        self._layer_list.itemChanged.connect(self._on_layer_visibility_changed)

    def _on_layer_visibility_changed(self, item: QListWidgetItem) -> None:
        """Alternar visibilidad de una capa Gerber y re-renderizar."""
        index = getattr(item, "_layer_index", None)
        if index is None:
            return
        visible = item.checkState() == Qt.CheckState.Checked
        # Re-renderizar el gerber con la nueva visibilidad.
        self._canvas.set_layer_visibility(index, visible)
        self._canvas.refresh_current_page()

    def _qcolor(self, hex_color: str) -> QColor:
        return QColor(hex_color)

    # ------------------------------------------------------------------
    # Modo limitado
    # ------------------------------------------------------------------

    def _update_import_buttons_state(self) -> None:
        """Actualizar estado de botones de importación según modo limitado."""
        if self._storage.limited_mode:
            self._import_button.setEnabled(False)
        else:
            self._import_button.setEnabled(True)

    def _update_limited_mode_warning(self) -> None:
        """Mostrar/ocultar advertencia de modo limitado."""
        warning_label = self._find_child_by_object_name("LimitedWarning")
        if self._storage.limited_mode:
            if warning_label is None:
                warning_label = QLabel("Modo limitado: el HDD no está disponible")
                warning_label.setObjectName("LimitedWarning")
                warning_label.setStyleSheet("color: #ff6b6b; padding: 8px;")
                import_card = None
                if self.content.count() > 0:
                    item = self.content.itemAt(0)
                    if item is not None:
                        import_card = item.widget()
                if import_card is not None:
                    import_layout = import_card.layout()
                    if import_layout is not None:
                        import_layout.insertWidget(0, warning_label)  # type: ignore[attr-defined]
            self._limited_mode_warning_shown = True
            self._import_button.setEnabled(False)
            self._load_button.setEnabled(False)
        else:
            if warning_label is not None:
                warning_label.deleteLater()
            self._limited_mode_warning_shown = False
            self._import_button.setEnabled(True)
            self._refresh_document_list()

    def _find_child_by_object_name(self, name: str) -> QLabel | None:
        """Buscar un widget hijo por objectName."""

        def search(widget: QWidget) -> QWidget | None:
            if widget.objectName() == name:
                return widget
            for child in widget.findChildren(QWidget):
                result = search(child)
                if result is not None:
                    return result
            return None

        result = search(self)
        return result if isinstance(result, QLabel) else None

    def set_limited_mode(self, limited: bool) -> None:
        """Cambiar al modo limitado (llamado desde la vista principal)."""
        self._update_limited_mode_warning()
        self._update_import_buttons_state()
        if limited:
            self._load_button.setEnabled(False)

    # ------------------------------------------------------------------
    # Anotaciones
    # ------------------------------------------------------------------

    def _on_canvas_clicked(self, x: float, y: float) -> None:
        """Manejar clic en el canvas: abrir diálogo para agregar anotación."""
        if self._current_document is None:
            return
        if self._storage.limited_mode:
            QMessageBox.information(
                self,
                "Modo limitado",
                "No se pueden agregar anotaciones en modo limitado.",
            )
            return

        page = self._canvas.current_page()
        kinds = ["marker", "note"]
        kind, ok = QInputDialog.getItem(
            self,
            "Tipo de anotación",
            "Seleccione el tipo:",
            kinds,
            0,
            False,
        )
        if not ok:
            return

        text: str | None = None
        if kind == "note":
            text, ok = QInputDialog.getText(
                self,
                "Texto de la nota",
                "Escriba el texto de la nota:",
            )
            if not ok:
                return

        self.add_annotation(page, x, y, kind, text)

    def add_annotation(self, page: int, x: float, y: float, kind: str, text: str | None = None) -> bool:
        """Agregar una anotación (marcador o nota)."""
        if self._current_document is None:
            return False
        try:
            self._service.add_annotation(
                self._current_document.id,
                page,
                x,
                y,
                kind,
                text,
            )
            self._canvas.refresh_markers()
            self._refresh_document_list()
            return True
        except ValueError as e:
            QMessageBox.warning(self, "Coordenada inválida", str(e))
            return False
        except RuntimeError as e:
            QMessageBox.information(self, "Modo limitado", str(e))
            return False

    def list_annotations(self, page: int) -> tuple[ElectronicAnnotation, ...]:
        """Listar anotaciones de una página."""
        if self._current_document is None:
            return ()
        return self._service.list_annotations(self._current_document.id, page)

    def delete_annotation(self, annotation_id: int) -> bool:
        """Eliminar una anotación con confirmación."""
        reply = QMessageBox.question(
            self,
            "Confirmar eliminación",
            "¿Estás seguro de que quieres eliminar esta anotación?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.No:
            return False
        try:
            result = self._service.delete_annotation(annotation_id)
            if result:
                self._canvas.refresh_markers()
                self._refresh_document_list()
            return result
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo eliminar la anotación: {e}")
            return False
