"""Vista de recuperación (unbricking) asistido: diagnóstico, plan y ejecución.

Sigue el patrón de FirmwareView: nunca simula hardware, exige confirmación
tipada para acciones destructivas y registra todo en auditoría.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QWidget,
)

from openmobile.core.device import DetectedDevice
from openmobile.core.recovery.models import RecoveryMode, RecoveryPlan
from openmobile.core.storage import StorageManager
from openmobile.services.audit_service import AuditService
from openmobile.services.device_service import DeviceService
from openmobile.services.recovery_service import RecoveryService
from openmobile.ui.views import SectionView, _card

_ACTION_SIDELOAD = "Sideload (ZIP)"
_ACTION_UPDATE = "Update (ZIP)"
_ACTION_FLASH = "Flash partición"
_ACTION_EDL_FLASH = "Flash EDL (qdl)"
_ACTION_WIPE = "Wipe (datos de fábrica)"
_ACTION_UNLOCK = "Desbloquear bootloader"
_ACTION_REBOOT = "Reiniciar"
_ACTION_REBOOT_RECOVERY = "Reiniciar a recovery"
_ACTION_INFO = "Info"


class RecoveryView(SectionView):
    """Diagnóstico y recuperación asistida de dispositivos Android e iPhone.

    La vista se alimenta del ``DeviceService`` (dispositivos detectados) y del
    ``RecoveryService`` (diagnóstico, planificación y ejecución). Toda acción
    destructiva requiere confirmación tipada del usuario.
    """

    def __init__(
        self,
        device_service: DeviceService,
        storage: StorageManager,
        audit: AuditService,
        recovery: RecoveryService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Recuperación",
            "Diagnóstico y recuperación asistida de dispositivos Android (todos "
            "los fabricantes) e iPhone. Soporta ADB recovery, fastboot, EDL y "
            "modo download. iOS solo diagnóstico y guía oficial.",
            parent,
        )
        self._device_service = device_service
        self._storage = storage
        self._audit = audit
        self._recovery = recovery

        self._current_plan: RecoveryPlan | None = None
        self._current_serial = ""
        self._current_device: DetectedDevice | None = None
        self._selected_file: str | None = None
        self._selected_programmer: str | None = None
        self._selected_raw_program: str | None = None

        # --- Tarjeta: diagnóstico ---
        diag_card, diag_layout = _card("Diagnóstico del dispositivo")

        self._device_combo = QComboBox()
        self._device_combo.setMinimumWidth(320)
        diag_layout.addWidget(QLabel("Dispositivo detectado:"))
        diag_layout.addWidget(self._device_combo)

        self._diagnose_button = QPushButton("Diagnosticar")
        self._diagnose_button.setObjectName("PrimaryButton")
        diag_layout.addWidget(self._diagnose_button)

        self._mode_label = QLabel("Modo: —")
        self._mode_label.setObjectName("MutedLabel")
        self._mode_label.setWordWrap(True)
        diag_layout.addWidget(self._mode_label)

        self._vendor_label = QLabel("Fabricante/Modelo: —")
        self._vendor_label.setObjectName("MutedLabel")
        self._vendor_label.setWordWrap(True)
        diag_layout.addWidget(self._vendor_label)

        self._can_label = QLabel("Recuperable: —")
        self._can_label.setObjectName("MutedLabel")
        diag_layout.addWidget(self._can_label)

        self._tool_label = QLabel("Herramienta: —")
        self._tool_label.setObjectName("MutedLabel")
        self._tool_label.setWordWrap(True)
        diag_layout.addWidget(self._tool_label)

        self._warning_label = QLabel()
        self._warning_label.setObjectName("MutedLabel")
        self._warning_label.setWordWrap(True)
        self._warning_label.setStyleSheet("color: #ffb3b3;")
        self._warning_label.setVisible(False)
        diag_layout.addWidget(self._warning_label)

        self.content.addWidget(diag_card)

        # --- Tarjeta: pasos guiados ---
        steps_card, steps_layout = _card("Pasos del asistente")
        self._steps_list = QListWidget()
        self._steps_list.setObjectName("DataList")
        self._steps_list.setMaximumHeight(160)
        steps_layout.addWidget(self._steps_list)
        self.content.addWidget(steps_card)

        # --- Tarjeta: acciones ---
        actions_card, actions_layout = _card("Acciones de recuperación")

        self._action_combo = QComboBox()
        self._action_combo.setMinimumWidth(260)
        actions_layout.addWidget(QLabel("Acción:"))
        actions_layout.addWidget(self._action_combo)

        self._file_button = QPushButton("Seleccionar archivo...")
        self._file_button.setVisible(False)
        actions_layout.addWidget(self._file_button)
        self._file_label = QLabel("Archivo: —")
        self._file_label.setObjectName("MutedLabel")
        self._file_label.setVisible(False)
        actions_layout.addWidget(self._file_label)

        self._partition_combo = QComboBox()
        self._partition_combo.addItems(
            ["boot", "init_boot", "vendor_boot", "dtbo", "recovery", "system", "vendor"]
        )
        self._partition_combo.setEnabled(False)
        actions_layout.addWidget(QLabel("Partición:"))
        actions_layout.addWidget(self._partition_combo)

        self._programmer_button = QPushButton("Seleccionar programador firehose...")
        self._programmer_button.setVisible(False)
        actions_layout.addWidget(self._programmer_button)
        self._programmer_label = QLabel("Programador: —")
        self._programmer_label.setObjectName("MutedLabel")
        self._programmer_label.setVisible(False)
        actions_layout.addWidget(self._programmer_label)

        self._raw_button = QPushButton("Seleccionar rawprogram.xml...")
        self._raw_button.setVisible(False)
        actions_layout.addWidget(self._raw_button)
        self._raw_label = QLabel("rawprogram.xml: —")
        self._raw_label.setObjectName("MutedLabel")
        self._raw_label.setVisible(False)
        actions_layout.addWidget(self._raw_label)

        self._execute_button = QPushButton("Ejecutar")
        self._execute_button.setObjectName("PrimaryButton")
        self._execute_button.setEnabled(False)
        actions_layout.addWidget(self._execute_button)

        self.content.addWidget(actions_card)

        if storage.limited_mode:
            warning = QLabel("Modo limitado: almacenamiento de volumen no disponible.")
            warning.setObjectName("LimitedWarning")
            warning.setStyleSheet("color: #ffb3b3;")
            self.content.addWidget(warning)

        self.content.addStretch(1)

        self._device_combo.currentIndexChanged.connect(self._on_device_changed)
        self._diagnose_button.clicked.connect(self._on_diagnose)
        self._action_combo.currentIndexChanged.connect(self._on_action_changed)
        self._file_button.clicked.connect(self._on_select_file)
        self._programmer_button.clicked.connect(self._on_select_programmer)
        self._raw_button.clicked.connect(self._on_select_raw_program)
        self._execute_button.clicked.connect(self._on_execute)

        self._reload_devices()

    # ------------------------------------------------------------------
    # Carga de dispositivos
    # ------------------------------------------------------------------

    def _reload_devices(self) -> None:
        self._device_combo.blockSignals(True)
        self._device_combo.clear()
        snapshot = self._device_service.snapshot
        devices = getattr(snapshot, "devices", [])
        for device in devices:
            label = device.label or "Dispositivo"
            vidpid = ""
            if device.vendor_id and device.product_id:
                vidpid = f" ({device.vendor_id}:{device.product_id})"
            self._device_combo.addItem(label + vidpid, device)
        self._device_combo.blockSignals(False)
        self._on_device_changed(self._device_combo.currentIndex())

    def _reset_selection(self) -> None:
        self._selected_file = None
        self._selected_programmer = None
        self._selected_raw_program = None
        self._file_label.setText("Archivo: —")
        self._programmer_label.setText("Programador: —")
        self._raw_label.setText("rawprogram.xml: —")
        self._file_button.setText("Seleccionar archivo...")
        self._programmer_button.setText("Seleccionar programador firehose...")
        self._raw_button.setText("Seleccionar rawprogram.xml...")

    def _clear_plan_display(self) -> None:
        self._current_plan = None
        self._mode_label.setText("Modo: —")
        self._vendor_label.setText("Fabricante/Modelo: —")
        self._can_label.setText("Recuperable: —")
        self._tool_label.setText("Herramienta: —")
        self._warning_label.setText("")
        self._warning_label.setVisible(False)
        self._steps_list.clear()
        self._action_combo.blockSignals(True)
        self._action_combo.clear()
        self._action_combo.setEnabled(False)
        self._action_combo.blockSignals(False)
        self._on_action_changed(-1)

    def _on_device_changed(self, index: int) -> None:
        self._current_device = self._device_combo.itemData(index)
        self._current_serial = ""
        self._reset_selection()
        self._clear_plan_display()

    # ------------------------------------------------------------------
    # Diagnóstico
    # ------------------------------------------------------------------

    def _on_diagnose(self) -> None:
        device = self._current_device
        if device is None:
            QMessageBox.warning(self, "Sin dispositivo", "Seleccione un dispositivo detectado.")
            return

        plan = self._recovery.diagnose(device)
        self._current_plan = plan
        self._current_serial = device.serial or ""

        self._mode_label.setText(f"Modo: {plan.device_profile.recovery_mode.value}")
        vendor = plan.device_profile.vendor or device.manufacturer or "—"
        model = plan.device_profile.model or device.model or "—"
        self._vendor_label.setText(f"Fabricante/Modelo: {vendor} {model}")
        self._can_label.setText(
            "Recuperable: Sí" if plan.can_recover else "Recuperable: No (solo diagnóstico/guía)"
        )
        self._tool_label.setText(self._tool_status_text(plan))

        self._warning_label.setText(plan.warning)
        self._warning_label.setVisible(bool(plan.warning))

        self._steps_list.clear()
        for step in plan.steps:
            self._steps_list.addItem(QListWidgetItem(step))

        self._populate_actions(plan)

    def _tool_status_text(self, plan: RecoveryPlan) -> str:
        if not plan.capabilities:
            return "Herramienta: sin capacidad registrada para este modo."
        capability = plan.capabilities[0]
        if capability.state.value in ("solo_guia", "no_soportado"):
            return "Herramienta: no aplica (solo diagnóstico y guía oficial)."
        tool = capability.tool or "desconocida"
        if self._recovery.tool_available_for_plan(plan):
            return f"Herramienta requerida: {tool} (disponible en PATH)."
        return f"Herramienta requerida: {tool} (no instalada en PATH)."

    def _actions_for_plan(self, plan: RecoveryPlan) -> list[str]:
        if not self._recovery.tool_available_for_plan(plan):
            return []
        mode = plan.device_profile.recovery_mode
        if mode == RecoveryMode.ANDROID_RECOVERY:
            return [_ACTION_SIDELOAD, _ACTION_REBOOT_RECOVERY]
        if mode == RecoveryMode.ANDROID_FASTBOOT:
            return [
                _ACTION_FLASH,
                _ACTION_UPDATE,
                _ACTION_WIPE,
                _ACTION_UNLOCK,
                _ACTION_REBOOT,
            ]
        if mode == RecoveryMode.ANDROID_EDL:
            return [_ACTION_EDL_FLASH]
        if mode == RecoveryMode.ANDROID_DOWNLOAD:
            return [_ACTION_FLASH, _ACTION_INFO]
        return []

    def _populate_actions(self, plan: RecoveryPlan) -> None:
        actions = self._actions_for_plan(plan)
        self._action_combo.blockSignals(True)
        self._action_combo.clear()
        if actions:
            self._action_combo.addItems(actions)
            self._action_combo.setEnabled(True)
        else:
            self._action_combo.addItem("Solo diagnóstico / guía oficial")
            self._action_combo.setEnabled(False)
        self._action_combo.setCurrentIndex(0)
        self._action_combo.blockSignals(False)
        self._on_action_changed(self._action_combo.currentIndex())

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------

    def _on_action_changed(self, index: int) -> None:
        plan = self._current_plan
        if plan is None or index < 0 or not self._action_combo.isEnabled():
            self._file_button.setVisible(False)
            self._file_label.setVisible(False)
            self._partition_combo.setEnabled(False)
            self._programmer_button.setVisible(False)
            self._programmer_label.setVisible(False)
            self._raw_button.setVisible(False)
            self._raw_label.setVisible(False)
            self._execute_button.setEnabled(False)
            return

        action_text = self._action_combo.itemText(index)
        is_edl = action_text == _ACTION_EDL_FLASH
        needs_file = action_text in (_ACTION_SIDELOAD, _ACTION_UPDATE, _ACTION_FLASH)
        needs_partition = action_text == _ACTION_FLASH

        self._file_button.setVisible(needs_file)
        self._file_label.setVisible(needs_file)
        self._partition_combo.setEnabled(needs_partition)
        self._programmer_button.setVisible(is_edl)
        self._programmer_label.setVisible(is_edl)
        self._raw_button.setVisible(is_edl)
        self._raw_label.setVisible(is_edl)
        self._execute_button.setEnabled(True)

    def _choose_file(self, title: str, file_filter: str) -> str | None:
        path, _ = QFileDialog.getOpenFileName(self, title, "", file_filter)
        return path or None

    def _on_select_file(self) -> None:
        action_text = self._action_combo.currentText()
        if action_text in (_ACTION_SIDELOAD, _ACTION_UPDATE):
            path = self._choose_file("Seleccionar archivo ZIP", "ZIP (*.zip);;Todos (*.*)")
        else:
            path = self._choose_file("Seleccionar imagen", "Imagen (*.img *.bin);;Todos (*.*)")
        if not path:
            return
        self._selected_file = path
        self._file_label.setText(f"Archivo: {Path(path).name}")
        self._file_button.setText(f"Cambiar archivo ({Path(path).name})")

    def _on_select_programmer(self) -> None:
        path = self._choose_file(
            "Seleccionar programador firehose",
            "Programador (*.mbn *.bin);;Todos (*.*)",
        )
        if path:
            self._selected_programmer = path
            self._programmer_label.setText(f"Programador: {Path(path).name}")

    def _on_select_raw_program(self) -> None:
        path = self._choose_file("Seleccionar rawprogram.xml", "XML (*.xml);;Todos (*.*)")
        if path:
            self._selected_raw_program = path
            self._raw_label.setText(f"rawprogram.xml: {Path(path).name}")

    def _on_execute(self) -> None:
        plan = self._current_plan
        if plan is None:
            return

        action_text = self._action_combo.currentText()
        if action_text not in self._actions_for_plan(plan):
            QMessageBox.warning(
                self,
                "Acción no disponible",
                "El modo detectado no permite ejecutar esa acción o falta la herramienta.",
            )
            return

        serial = self._current_serial
        if not serial:
            QMessageBox.warning(
                self,
                "Sin serial",
                "No se pudo obtener el serial del dispositivo; no se ejecuta la acción.",
            )
            return

        action = ""
        zip_path: str | None = None
        image_path: str | None = None
        partition: str | None = None
        bootloader = False
        xml_programmer: str | None = None
        raw_program: str | None = None
        if action_text == _ACTION_SIDELOAD:
            if not self._selected_file:
                QMessageBox.warning(self, "Falta archivo", "Seleccione un archivo ZIP.")
                return
            action = "sideload"
            zip_path = self._selected_file
        elif action_text == _ACTION_UPDATE:
            if not self._selected_file:
                QMessageBox.warning(self, "Falta archivo", "Seleccione un archivo ZIP.")
                return
            action = "update"
            zip_path = self._selected_file
        elif action_text == _ACTION_FLASH:
            if not self._selected_file:
                QMessageBox.warning(self, "Falta archivo", "Seleccione una imagen.")
                return
            action = "flash"
            image_path = self._selected_file
            partition = self._partition_combo.currentText()
        elif action_text == _ACTION_EDL_FLASH:
            if not self._selected_programmer or not self._selected_raw_program:
                QMessageBox.warning(
                    self,
                    "Faltan archivos",
                    "Seleccione el programador firehose y rawprogram.xml.",
                )
                return
            action = "flash"
            xml_programmer = self._selected_programmer
            raw_program = self._selected_raw_program
        elif action_text == _ACTION_WIPE:
            action = "wipe"
        elif action_text == _ACTION_UNLOCK:
            action = "unlock"
        elif action_text in (_ACTION_REBOOT, _ACTION_REBOOT_RECOVERY):
            action = "reboot"
        elif action_text == _ACTION_INFO:
            action = "info"
        else:
            return

        def confirm_cb(expected: str) -> bool:
            confirm, ok = QInputDialog.getText(
                self,
                "CONFIRMACIÓN REQUERIDA",
                f"Escriba exactamente lo siguiente para proceder:\n\n{expected}",
            )
            return ok and confirm == expected

        result = self._recovery.execute(
            plan,
            action,
            confirm_cb,
            serial=serial,
            zip_path=zip_path,
            image_path=image_path,
            partition=partition,
            bootloader=bootloader,
            xml_programmer=xml_programmer,
            raw_program=raw_program,
        )

        if result.result == "cancelled":
            QMessageBox.information(self, "Cancelado", "Operación cancelada por el usuario.")
        elif result.ok:
            QMessageBox.information(
                self,
                "Comando ejecutado",
                "El comando se ejecutó correctamente. Verifique el estado del dispositivo "
                "manualmente; no se declara recuperado automáticamente.",
            )
        else:
            QMessageBox.critical(
                self,
                "Error",
                f"Fallo al ejecutar '{action}': {result.details or 'sin detalles'}",
            )


def build_recovery_view(
    device_service: DeviceService,
    storage: StorageManager,
    audit: AuditService,
    recovery: RecoveryService,
) -> QWidget:
    """Factory para construir la vista de recuperación con sus dependencias."""
    return RecoveryView(device_service, storage, audit, recovery)
