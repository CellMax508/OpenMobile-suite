"""Vista de gestión de firmware."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QWidget,
)

from openmobile.core.firmware.catalog import FirmwareCatalog
from openmobile.core.firmware.model import FirmwareEntry
from openmobile.core.storage import StorageManager
from openmobile.services.flashing_service import FlashingService
from openmobile.ui.views import SectionView, _card


class FirmwareView(SectionView):
    """Gestión de catálogo de firmware, checksums y flashing."""

    def __init__(
        self,
        catalog: FirmwareCatalog,
        storage: StorageManager,
        flashing: FlashingService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Firmware",
            "Catálogo de firmware, verificación de checksums y flashing guiado.",
            parent,
        )
        self._catalog = catalog
        self._storage = storage
        self._flashing = flashing
        self._entries: list[FirmwareEntry] = []

        card, layout = _card("Catálogo de firmware")

        self.import_button = QPushButton("Importar firmware al HDD...")
        layout.addWidget(self.import_button)

        self.catalog_list = QListWidget()
        layout.addWidget(self.catalog_list)

        self.flash_button = QPushButton("Flashear seleccionado")
        self.flash_button.setEnabled(False)
        layout.addWidget(self.flash_button)

        self.content.addWidget(card)

        if storage.limited_mode:
            warning = QLabel("No disponible en modo limitado: HDD no montado.")
            warning.setObjectName("LimitedWarning")
            warning.setStyleSheet("color: #ffb3b3;")
            self.content.addWidget(warning)
            self.flash_button.setEnabled(False)
            self.import_button.setEnabled(False)
        else:
            self._load_catalog()

        self.import_button.clicked.connect(self._on_import)
        self.catalog_list.itemSelectionChanged.connect(self._on_selection_changed)
        self.flash_button.clicked.connect(self._on_flash)

    def _load_catalog(self) -> None:
        """Carga el catálogo desde la DB y el HDD."""
        self.catalog_list.clear()
        self._entries = self._catalog.list_all()
        for entry in self._entries:
            item = QListWidgetItem(entry.label)
            item.setData(1000, entry) # Guardar referencia al objeto
            self.catalog_list.addItem(item)

    def _on_import(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar firmware", "", "Firmware (*.img *.zip);;Todos (*.*)"
        )
        if not path_str:
            return

        from pathlib import Path
        source = Path(path_str)

        sha256, ok = QInputDialog.getText(
            self, "Verificación SHA-256", "Ingrese el SHA-256 esperado (obligatorio):"
        )
        if not ok or not sha256.strip():
            QMessageBox.warning(self, "Error", "El SHA-256 es obligatorio.")
            return

        model, _ = QInputDialog.getText(self, "Información", "Modelo (opcional):")
        version, _ = QInputDialog.getText(self, "Información", "Versión (opcional):")

        entry = self._catalog.import_firmware(
            source, sha256.strip(), model=model or None, version=version or None
        )
        if entry:
            QMessageBox.information(self, "Éxito", "Firmware importado correctamente.")
            self._load_catalog()
        else:
            QMessageBox.critical(self, "Error", "Fallo al importar: checksum inválido o error de copia.")

    def _on_selection_changed(self) -> None:
        self.flash_button.setEnabled(len(self.catalog_list.selectedItems()) > 0)

    def _on_flash(self) -> None:
        items = self.catalog_list.selectedItems()
        if not items:
            return
        entry: FirmwareEntry = items[0].data(1000)

        # 1. Staging
        staged = self._catalog.stage_firmware(entry)
        if not staged:
            QMessageBox.critical(self, "Error", "Fallo al preparar staging (NVMe) o checksum fallido.")
            return

        # 2. Obtener serial (simplificado: pedir al usuario si no hay uno activo en la sesión)
        # En una integración completa, el DeviceService daría el serial del dispositivo seleccionado.
        serial, ok = QInputDialog.getText(
            self, "Dispositivo", "Ingrese el número de serie del dispositivo fastboot:"
        )
        if not ok or not serial:
            self._catalog.clean_staging()
            return

        # 3. Flasheo con confirmación tipada
        def confirm_cb(expected: str) -> bool:
            confirm, ok = QInputDialog.getText(
                self,
                "CONFIRMACIÓN REQUERIDA",
                f"Escriba exactamente lo siguiente para proceder:\n\n{expected}",
            )
            return ok and confirm == expected

        success = self._flashing.flash(entry, staged, serial, confirm_cb)
        self._catalog.clean_staging()

        if success:
            QMessageBox.information(self, "Éxito", "Flasheo completado correctamente.")
        else:
            QMessageBox.critical(self, "Error", "Fallo el flasheo. Revise los logs.")
