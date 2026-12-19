"""Vista de administración de datos: backups, explorador y gestión de APKs."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QWidget,
)

from openmobile.core.storage import StorageManager
from openmobile.services.data_service import AppBackupEntry, DataService, FileMeta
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
        self._exp_current_path = "/sdcard"

        if storage.limited_mode:
            warning = QLabel("Modo limitado: almacenamiento de volumen no disponible.")
            warning.setObjectName("LimitedWarning")
            warning.setStyleSheet("color: #ffb3b3;")
            self.content.addWidget(warning)

        # --- Tarjeta de Backups y Restauración ---
        b_card, b_layout = _card("Backups y Restauración de Aplicaciones")

        self.backup_btn = QPushButton("Crear Backup de App (APK)...")
        b_layout.addWidget(self.backup_btn)

        self.backup_data_btn = QPushButton("Crear Backup de Datos...")
        b_layout.addWidget(self.backup_data_btn)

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

        exp_nav = QHBoxLayout()
        self.exp_path_edit = QLineEdit(self._exp_current_path)
        self.exp_path_edit.setPlaceholderText("Ruta remota (ej. /sdcard)")
        exp_nav.addWidget(self.exp_path_edit)

        self.exp_go_btn = QPushButton("Ir")
        exp_nav.addWidget(self.exp_go_btn)
        exp_layout.addLayout(exp_nav)

        self.explore_btn = QPushButton("Explorar Ruta")
        exp_layout.addWidget(self.explore_btn)

        self.pull_btn = QPushButton("Descargar Seleccionado...")
        self.pull_btn.setEnabled(False)
        exp_layout.addWidget(self.pull_btn)

        self.push_btn = QPushButton("Subir Archivo...")
        self.push_btn.setEnabled(False)
        exp_layout.addWidget(self.push_btn)

        self.exp_list = QListWidget()
        exp_layout.addWidget(self.exp_list)

        self.content.addWidget(exp_card)

        limited = storage.limited_mode
        for btn in (
            self.backup_btn,
            self.backup_data_btn,
            self.restore_btn,
            self.install_apk_btn,
            self.uninstall_btn,
            self.explore_btn,
            self.explore_btn,
            self.pull_btn,
            self.push_btn,
        ):
            btn.setEnabled(False)

        if not limited:
            self._load_backups()
            for btn in (
                self.backup_btn,
                self.backup_data_btn,
                self.install_apk_btn,
                self.uninstall_btn,
                self.explore_btn,
                self.pull_btn,
                self.push_btn,
            ):
                btn.setEnabled(True)

        self.backup_btn.clicked.connect(self._on_backup_app)
        self.backup_data_btn.clicked.connect(self._on_backup_data)
        self.backups_list.itemSelectionChanged.connect(
            lambda: self.restore_btn.setEnabled(
                not limited and bool(self.backups_list.selectedItems())
            )
        )
        self.restore_btn.clicked.connect(self._on_restore)
        self.install_apk_btn.clicked.connect(self._on_install_apk)
        self.uninstall_btn.clicked.connect(self._on_uninstall)
        self.explore_btn.clicked.connect(self._on_explore)
        self.exp_go_btn.clicked.connect(self._on_explore_go)
        self.exp_list.itemSelectionChanged.connect(
            lambda: self.pull_btn.setEnabled(
                not limited and bool(self.exp_list.selectedItems())
            )
        )
        self.pull_btn.clicked.connect(self._on_pull_file)
        self.push_btn.clicked.connect(self._on_push_file)

    def _get_active_serial(self) -> str | None:
        snapshot = self._device_service.snapshot
        connected = [d for d in snapshot.devices if d.transport == "adb" and d.serial]
        if connected:
            return connected[0].serial
        return None

    def _load_backups(self) -> None:
        self.backups_list.clear()
        for entry in self._data_service.list_backups():
            tipo = entry.backup_type
            item = QListWidgetItem(
                f"[{tipo}] {entry.package_name} · {entry.created_at} · {entry.size_bytes} bytes"
            )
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

    def _on_backup_data(self) -> None:
        serial = self._get_active_serial()
        if not serial:
            serial, ok = QInputDialog.getText(self, "Dispositivo", "Ingrese el número de serie ADB:")
            if not ok or not serial:
                return

        packages = self._data_service.list_packages(serial)
        if not packages:
            QMessageBox.warning(self, "Aviso", "No se encontraron paquetes o el dispositivo no responde.")
            return

        pkg, ok = QInputDialog.getItem(
            self, "Seleccionar Paquete", "Paquete a respaldar (datos):", list(packages), 0, False
        )
        if not ok or not pkg:
            return

        entry = self._data_service.backup_app_data(serial, pkg)
        if entry:
            QMessageBox.information(self, "Éxito", f"Backup de datos guardado en {entry.rel_path}")
            self._load_backups()
        else:
            QMessageBox.critical(self, "Error", "Fallo al realizar el backup de datos.")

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
            self._load_backups()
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

        path_str, ok = QInputDialog.getText(self, "Explorador ADB", "Ruta remota:", text=self._exp_current_path)
        if not ok or not path_str.strip():
            return

        self._exp_current_path = path_str.strip()
        self.exp_path_edit.setText(self._exp_current_path)
        self._refresh_explorer(serial)

    def _on_explore_go(self) -> None:
        serial = self._get_active_serial()
        if not serial:
            serial, ok = QInputDialog.getText(self, "Dispositivo", "Ingrese el número de serie ADB:")
            if not ok or not serial:
                return
        self._exp_current_path = self.exp_path_edit.text().strip() or "/sdcard"
        self._refresh_explorer(serial)

    def _refresh_explorer(self, serial: str) -> None:
        self.exp_list.clear()
        files = self._data_service.explore_list(serial, self._exp_current_path)
        for f in files:
            t = "[DIR]" if f.is_dir else "[FILE]"
            item = QListWidgetItem(f"{t} {f.name} ({f.size} bytes) · {f.permissions}")
            item.setData(1000, f)
            self.exp_list.addItem(item)

    def _on_pull_file(self) -> None:
        items = self.exp_list.selectedItems()
        if not items:
            return
        f: FileMeta = items[0].data(1000)

        serial = self._get_active_serial()
        if not serial:
            serial, ok = QInputDialog.getText(self, "Dispositivo", "Ingrese el número de serie ADB:")
            if not ok or not serial:
                return

        local_path, _ = QFileDialog.getSaveFileName(self, "Guardar archivo", f.name)
        if not local_path:
            return

        ok = self._data_service.pull_file(serial, f.path, Path(local_path))
        if ok:
            QMessageBox.information(self, "Éxito", f"Archivo descargado en {local_path}")
        else:
            QMessageBox.critical(self, "Error de ADB", "No se pudo descargar el archivo.")

    def _on_push_file(self) -> None:
        serial = self._get_active_serial()
        if not serial:
            serial, ok = QInputDialog.getText(self, "Dispositivo", "Ingrese el número de serie ADB:")
            if not ok or not serial:
                return

        local_path, _ = QFileDialog.getOpenFileName(self, "Seleccionar archivo para subir", "", "Todos (*.*)")
        if not local_path:
            return

        remote_path, ok = QInputDialog.getText(
            self, "Ruta remota destino", "Ruta en el dispositivo:", text=f"{self._exp_current_path}/"
        )
        if not ok or not remote_path.strip():
            return

        ok_push = self._data_service.push_file(serial, Path(local_path), remote_path.strip())
        if ok_push:
            QMessageBox.information(self, "Éxito", "Archivo subido correctamente.")
            self._refresh_explorer(serial)
        else:
            QMessageBox.critical(self, "Error de ADB", "No se pudo subir el archivo.")
