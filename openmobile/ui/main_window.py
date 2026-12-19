"""Ventana principal de la aplicación (etapa 1: esqueleto vacío con estado de storage)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from openmobile.core.storage import StorageManager


class MainWindow(QMainWindow):
    """Ventana principal.

    Muestra un área central vacía (estado real) y un banner inferior con el
    estado del almacenamiento (modo normal o modo limitado).
    """

    def __init__(self, storage: StorageManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._storage = storage

        self.setWindowTitle("OpenMobile Suite")
        self.resize(1024, 768)

        central = QWidget()
        self.setCentralWidget(central)

        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Área central vacía (estado real: sin módulos funcionales aún).
        self._empty_label = QLabel("OpenMobile Suite — estado vacío (etapa 1)")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._empty_label, stretch=1)

        # Banner inferior con estado de storage.
        self._storage_banner = QLabel()
        self._storage_banner.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._storage_banner.setStyleSheet(
            "QLabel { padding: 6px 12px; font-size: 12px; }"
        )
        layout.addWidget(self._storage_banner)

        self._refresh_banner()

    def _refresh_banner(self) -> None:
        data_root = str(self._storage.paths.data_root)
        if self._storage.limited_mode:
            self._storage_banner.setText(
                f"Modo limitado: almacenamiento de volumen no disponible ({data_root}). "
                "Firmware, backups y adjuntos deshabilitados."
            )
            self._storage_banner.setStyleSheet(
                "QLabel { padding: 6px 12px; font-size: 12px; "
                "background: #8a1f1f; color: #ffffff; }"
            )
        else:
            self._storage_banner.setText(
                f"Almacenamiento disponible: {data_root}"
            )
            self._storage_banner.setStyleSheet(
                "QLabel { padding: 6px 12px; font-size: 12px; "
                "background: #1f5c1f; color: #ffffff; }"
            )

    def storage_limited(self) -> bool:
        """Devuelve True si la aplicación está en modo limitado."""
        return self._storage.limited_mode
