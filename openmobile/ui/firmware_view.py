"""Vista de gestión de firmware."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QLabel,
    QListWidget,
    QPushButton,
    QWidget,
)

from openmobile.core.firmware.catalog import FirmwareCatalog
from openmobile.core.storage import StorageManager
from openmobile.ui.views import SectionView, _card


class FirmwareView(SectionView):
    """Gestión de catálogo de firmware, checksums y flashing."""

    def __init__(self, catalog: FirmwareCatalog, storage: StorageManager, parent: QWidget | None = None) -> None:
        super().__init__(
            "Firmware",
            "Catálogo de firmware, verificación de checksums y flashing guiado.",
            parent,
        )
        self._catalog = catalog
        self._storage = storage

        card, layout = _card("Catálogo de firmware")

        self.catalog_list = QListWidget()
        layout.addWidget(self.catalog_list)

        self.flash_button = QPushButton("Flashear seleccionado")
        self.flash_button.setEnabled(False)
        layout.addWidget(self.flash_button)

        self.content.addWidget(card)

        if storage.limited_mode:
            warning = QLabel("No disponible en modo limitado: HDD no montado.")
            warning.setStyleSheet("color: #ffb3b3;")
            self.content.addWidget(warning)
            self.flash_button.setEnabled(False)
        else:
            self._load_catalog()

    def _load_catalog(self) -> None:
        """Carga el catálogo desde el HDD."""
        self.catalog_list.clear()
        firmware_dir = self._storage.paths.firmware_dir
        if firmware_dir.exists():
            for item in firmware_dir.iterdir():
                if item.suffix in (".img", ".zip"):
                    self.catalog_list.addItem(item.name)
