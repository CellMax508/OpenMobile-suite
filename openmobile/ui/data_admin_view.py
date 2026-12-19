"""Vista de administración de datos: backups, explorador y gestión de APKs."""

from __future__ import annotations

from pathlib import Path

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

from openmobile.core.storage import StorageManager
from openmobile.services.data_service import AppBackupEntry, DataService
from openmobile.services.device_service import DeviceService
from openmobile.ui.views import SectionView, _card


class DataAdminView(SectionView):
    """Gestión de datos: backups por app, explorador de archivos y APKs."""

    def __init__(
        self,
        data_service: DataService,
        storage: StorageManager,
        device_service: DeviceService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Administrador de datos",
            "Copias de seguridad por aplicación, explorador de archivos vía adb shell y gestión de APKs.",
            parent,
        )
        self._data_service = data_service
        self._storage = storage
        self._device_service = device_service

        if storage.limited_mode:
            warning = QLabel("Modo limitado: almacenamiento de volumen no disponible.")
            warning.setObjectName("LimitedWarning")
            warning.setStyleSheet("color: #ffb3b3;")
            self.content.addWidget(warning)

        # --- Tarjeta de Backups y Restauración ---
        b_card, b_layout = _card("Backups y Restauración de Aplicaciones")

        self.backup_btn = QPushButton("Crear Backup de App...")
        b_layout.addWidget(self.backup_btn)

        self.backups_list = QListWidget()
        b_layout.addWidget(self.backups_list)

        self.restore_btn = QPushButton("Restaurar Backup Seleccionado")
        self.restore_btn.setEnabled(False)
        b_layout.addWidget(self.restore_btn)

        self.content.addWidget(b_card)

        # --- Tarjeta de APKs ---
        apk_card, apk_layout = _card("Gestión de Aplicaciones (APK)")

        self.install_apk_btn = QPushButton("Instalar APK en Dispositivo...")
        apk_layout.addWidget(self.install_apk_btn)

        self.uninstall_btn = QPushButton("Desinstalar Paquete...")
        apk_layout.addWidget(self.uninstall_btn)

        self.content.addWidget(apk_card)

        # --- Tarjeta de Explorador de Archivos ---
        exp_card, exp_layout = _card("Explorador de Archivos (adb shell)")

        self.explore_btn = QPushButton("Explorar / Sincronizar Ruta...")
        exp_layout.addWidget(self.explore_btn)

        self.exp_list = QListWidget()
        exp_layout.addWidget(self.exp_list)

        self.content.addWidget(exp_card)

        if storage.limited_mode:
            for btn in (self.backup_btn, self.restore_btn, self.install_apk_btn, self.uninstall_btn, self.explore_btn):
                btn.setEnabled(False)
        else:
            self._load_backups()

        self.backup_btn.clicked.connect(self._on_backup_app)
        self.backups_list.itemSelectionChanged.connect(lambda: self.restore_btn.setEnabled(bool(self.backups_list.selectedItems())))
        self.restore_btn.clicked.connect(self._on_restore)
        self.install_apk_btn.clicked.connect(self._on_install_apk)
        self.uninstall_btn.clicked.connect(self._on_uninstall)
        self.explore_btn.clicked.connect(self._on_explore)

    def _get_active_serial(self) -> str | None:
        snapshot = self._device_service.snapshot
        connected = [d for d in snapshot.devices if d.transport == "adb" and d.serial]
        if connected:
            return connected[0].serial
        # Fallback si hay un serial ingresado o para tests
        return None

    def _load_backups(self) -> None:
        self.backups_list.clear()
        for entry in self._data_service.list_backups():
            item = QListWidgetItem(f"{entry.package_name} · {entry.created_at} · {entry.size_bytes} bytes")
            item.setData(1000, entry)
            self.backups_list.addItem(item)

    def _on_backup_app(self) -> None:
        serial = self._get_active_serial()
        if not serial:
            serial, ok = QInputDialog.getText(self, "Dispositivo", "Ingrese el número de serie ADB:")
            if not ok or not serial:
                return

        packages = self._data_service.list_packages(serial)
        if not packages:
            QMessageBox.warning(self, "Aviso", "No se encontraron paquetes o el dispositivo no responde.")
            return

        pkg, ok = QInputDialog.getItem(self, "Seleccionar Paquete", "Paquete a respaldar:", list(packages), 0, False)
        if not ok or not pkg:
            return

        entry = self._data_service.backup_app(serial, pkg)
        if entry:
            QMessageBox.information(self, "Éxito", f"Backup guardado correctamente en {entry.rel_path}")
            self._load_backups()
        else:
            QMessageBox.critical(self, "Error", "Fallo al realizar el backup.")

    def _on_restore(self) -> None:
        items = self.backups_list.selectedItems()
        if not items:
            return
        entry: AppBackupEntry = items[0].data(1000)

        serial = self._get_active_serial()
        if not serial:
            serial, ok = QInputDialog.getText(self, "Dispositivo", "Ingrese el número de serie ADB para restaurar:")
            if not ok or not serial:
                return

        expected = f"RESTAURAR {entry.package_name}"
        confirm, ok = QInputDialog.getText(
            self,
            "CONFIRMACIÓN TIPADA",
            f"Para restaurar {entry.package_name}, escriba exactamente:\n\n{expected}",
        )
        if not ok or confirm != expected:
            QMessageBox.warning(self, "Cancelado", "Confirmación incorrecta.")
            return

        success = self._data_service.restore_backup(entry, serial, confirm)
        if success:
            QMessageBox.information(self, "Éxito", "Restauración completada correctamente.")
        else:
            QMessageBox.critical(self, "Error", "Fallo la restauración. Verifique checksum o logs.")

    def _on_install_apk(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(self, "Seleccionar APK", "", "APK (*.apk);;Todos (*.*)")
        if not path_str:
            return

        serial = self._get_active_serial()
        if not serial:
            serial, ok = QInputDialog.getText(self, "Dispositivo", "Ingrese el número de serie ADB:")
            if not ok or not serial:
                return

        ok, err = self._data_service.install_apk(serial, Path(path_str))
        if ok:
            QMessageBox.information(self, "Éxito", "APK instalado correctamente.")
        else:
            QMessageBox.critical(self, "Error de ADB", f"No se pudo instalar el APK:\n{err}")

    def _on_uninstall(self) -> None:
        serial = self._get_active_serial()
        if not serial:
            serial, ok = QInputDialog.getText(self, "Dispositivo", "Ingrese el número de serie ADB:")
            if not ok or not serial:
                return

        pkg, ok = QInputDialog.getText(self, "Desinstalar Paquete", "Ingrese el nombre del paquete (ej. com.example.app):")
        if not ok or not pkg.strip():
            return

        expected = f"DESINSTALAR {pkg.strip()}"
        confirm, ok = QInputDialog.getText(
            self,
            "CONFIRMACIÓN TIPADA",
            f"Para desinstalar, escriba exactamente:\n\n{expected}",
        )
        if not ok or confirm != expected:
            QMessageBox.warning(self, "Cancelado", "Confirmación incorrecta.")
            return

        ok, err = self._data_service.uninstall_app(serial, pkg.strip())
        if ok:
            QMessageBox.information(self, "Éxito", "Paquete desinstalado correctamente.")
        else:
            QMessageBox.critical(self, "Error de ADB", f"No se pudo desinstalar:\n{err}")

    def _on_explore(self) -> None:
        serial = self._get_active_serial()
        if not serial:
            serial, ok = QInputDialog.getText(self, "Dispositivo", "Ingrese el número de serie ADB:")
            if not ok or not serial:
                return

        path_str, ok = QInputDialog.getText(self, "Explorador ADB", "Ruta remota:", text="/sdcard")
        if not ok or not path_str.strip():
            return

        self.exp_list.clear()
        files = self._data_service.explore_list(serial, path_str.strip())
        for f in files:
            t = "[DIR]" if f.is_dir else "[FILE]"
            self.exp_list.addItem(f"{t} {f.name} ({f.size} bytes) · {f.permissions}")
