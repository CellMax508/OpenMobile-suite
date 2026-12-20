"""Vista de Herramientas Android: shell ADB, captura de pantalla y control de entrada.

Todas las acciones llaman a ``AndroidToolsService`` y muestran la salida o el
error real de ``adb``. En modo limitado (HDD ausente) se muestra
``LimitedWarning`` y se deshabilita la captura de pantalla (se guarda en HDD);
el shell y el control de entrada siguen disponibles porque no escriben en el HDD.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QWidget,
)

from openmobile.core.device import DeviceSnapshot
from openmobile.core.storage import StorageManager
from openmobile.services.android_tools_service import AndroidToolsService, ShellResult
from openmobile.services.device_service import DeviceService
from openmobile.ui.views import SectionView, _card

_KEYCODES = (
    "KEYCODE_HOME",
    "KEYCODE_BACK",
    "KEYCODE_POWER",
    "KEYCODE_VOLUME_UP",
    "KEYCODE_VOLUME_DOWN",
    "KEYCODE_ENTER",
    "KEYCODE_WAKEUP",
)


class AndroidToolsView(SectionView):
    """Utilidades ADB reales sobre el dispositivo seleccionado."""

    def __init__(
        self,
        service: AndroidToolsService,
        storage: StorageManager,
        device_service: DeviceService | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Herramientas Android",
            "Shell ADB, captura de pantalla y control de entrada (tap, swipe, teclas).",
            parent,
        )
        self._service = service
        self._storage = storage
        self._device_service = device_service

        if storage.limited_mode:
            warning = QLabel(
                "Modo limitado: almacenamiento de volumen (HDD) no disponible; "
                "la captura de pantalla está deshabilitada."
            )
            warning.setObjectName("LimitedWarning")
            warning.setStyleSheet("color: #ffb3b3;")
            warning.setWordWrap(True)
            self.content.addWidget(warning)

        # --- Selector de dispositivo ---
        device_card, device_layout = _card("Dispositivo")
        device_row = QHBoxLayout()
        device_row.addWidget(QLabel("Dispositivo ADB:"))
        self.device_combo = QComboBox()
        self.device_combo.setMinimumWidth(320)
        device_row.addWidget(self.device_combo, stretch=1)
        self.refresh_button = QPushButton("Actualizar")
        device_row.addWidget(self.refresh_button)
        device_layout.addLayout(device_row)
        self.content.addWidget(device_card)

        # --- Shell ADB ---
        shell_card, shell_layout = _card("Shell ADB")
        shell_row = QHBoxLayout()
        self.command_input = QLineEdit()
        self.command_input.setPlaceholderText(
            "Comando para adb shell (p. ej. getprop ro.product.model)"
        )
        self.run_button = QPushButton("Ejecutar")
        shell_row.addWidget(self.command_input, stretch=1)
        shell_row.addWidget(self.run_button)
        shell_layout.addLayout(shell_row)
        self.output_view = QPlainTextEdit()
        self.output_view.setReadOnly(True)
        self.output_view.setPlaceholderText("Salida del comando ADB")
        self.output_view.setMaximumBlockCount(2000)
        self.output_view.setMinimumHeight(140)
        shell_layout.addWidget(self.output_view)
        self.content.addWidget(shell_card)

        # --- Captura de pantalla ---
        shot_card, shot_layout = _card("Captura de pantalla")
        self.screenshot_button = QPushButton("Capturar pantalla")
        shot_layout.addWidget(self.screenshot_button)
        self.screenshot_label = QLabel("Sin capturas todavía.")
        self.screenshot_label.setObjectName("MutedLabel")
        self.screenshot_label.setWordWrap(True)
        shot_layout.addWidget(self.screenshot_label)
        self.screenshot_preview = QLabel()
        self.screenshot_preview.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        )
        shot_layout.addWidget(self.screenshot_preview)
        self.content.addWidget(shot_card)

        # --- Control de entrada ---
        ctrl_card, ctrl_layout = _card("Control de entrada")

        tap_row = QHBoxLayout()
        tap_row.addWidget(QLabel("Tap:"))
        tap_row.addWidget(QLabel("X"))
        self.tap_x = self._make_spin(0, 100000, 500)
        tap_row.addWidget(self.tap_x)
        tap_row.addWidget(QLabel("Y"))
        self.tap_y = self._make_spin(0, 100000, 500)
        tap_row.addWidget(self.tap_y)
        self.tap_button = QPushButton("Enviar tap")
        tap_row.addWidget(self.tap_button)
        tap_row.addStretch(1)
        ctrl_layout.addLayout(tap_row)

        swipe_row = QHBoxLayout()
        swipe_row.addWidget(QLabel("Swipe:"))
        self.swipe_x1 = self._make_spin(0, 100000, 500)
        self.swipe_y1 = self._make_spin(0, 100000, 1200)
        self.swipe_x2 = self._make_spin(0, 100000, 500)
        self.swipe_y2 = self._make_spin(0, 100000, 300)
        self.swipe_duration = self._make_spin(1, 60000, 300)
        self.swipe_duration.setSuffix(" ms")
        for label, widget in (
            ("X1", self.swipe_x1),
            ("Y1", self.swipe_y1),
            ("X2", self.swipe_x2),
            ("Y2", self.swipe_y2),
            ("Duración", self.swipe_duration),
        ):
            swipe_row.addWidget(QLabel(label))
            swipe_row.addWidget(widget)
        self.swipe_button = QPushButton("Enviar swipe")
        swipe_row.addWidget(self.swipe_button)
        swipe_row.addStretch(1)
        ctrl_layout.addLayout(swipe_row)

        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("Tecla:"))
        self.key_combo = QComboBox()
        self.key_combo.setEditable(True)
        self.key_combo.addItems(_KEYCODES)
        key_row.addWidget(self.key_combo)
        self.key_button = QPushButton("Enviar tecla")
        key_row.addWidget(self.key_button)
        key_row.addStretch(1)
        ctrl_layout.addLayout(key_row)

        self.content.addWidget(ctrl_card)

        # --- Estado ---
        self.status_label = QLabel("Listo.")
        self.status_label.setObjectName("MutedLabel")
        self.status_label.setWordWrap(True)
        self.content.addWidget(self.status_label)

        if storage.limited_mode:
            self.screenshot_button.setEnabled(False)

        self._populate_devices(
            self._device_service.snapshot if self._device_service is not None else None
        )

        self.refresh_button.clicked.connect(self._on_refresh)
        self.run_button.clicked.connect(self._on_run_shell)
        self.screenshot_button.clicked.connect(self._on_screenshot)
        self.tap_button.clicked.connect(self._on_tap)
        self.swipe_button.clicked.connect(self._on_swipe)
        self.key_button.clicked.connect(self._on_key)
        if self._device_service is not None:
            self._device_service.devices_changed.connect(self._on_devices_changed)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _make_spin(minimum: int, maximum: int, value: int) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setValue(value)
        spin.setMaximumWidth(110)
        return spin

    def _selected_serial(self) -> str | None:
        data = self.device_combo.currentData()
        return str(data) if data else None

    def _populate_devices(self, snapshot: DeviceSnapshot | None) -> None:
        previous = self.device_combo.currentData()
        self.device_combo.clear()
        if snapshot is None:
            self.device_combo.addItem("(sin dispositivo ADB)", None)
            return
        adb_devices = [device for device in snapshot.devices if device.transport == "adb"]
        if not adb_devices:
            self.device_combo.addItem("(sin dispositivo ADB)", None)
            return
        for device in adb_devices:
            serial = device.serial or ""
            label = (
                f"{serial or 'sin serial'} · "
                f"{device.model or device.product or 'desconocido'} · {device.state}"
            )
            self.device_combo.addItem(label, serial or None)
            if previous and serial == previous:
                self.device_combo.setCurrentIndex(self.device_combo.count() - 1)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #ffb3b3;" if error else "")

    def _show_shell_result(self, result: ShellResult) -> None:
        if result.ok:
            self.output_view.setPlainText(result.stdout or "(sin salida)")
            self._set_status(f"OK: {result.command}")
            return
        parts = [
            part
            for part in (result.error, result.stderr, result.stdout)
            if part and part.strip()
        ]
        self.output_view.setPlainText("\n".join(parts) or "Error desconocido")
        self._set_status(f"Error: {result.error or 'adb shell falló'}", error=True)

    def _run_control(self, action: Callable[[], ShellResult]) -> None:
        try:
            result = action()
        except ValueError as exc:
            self._set_status(str(exc), error=True)
            return
        if result.ok:
            self._set_status(f"OK: {result.command}")
        else:
            self._set_status(f"Error: {result.error or 'el comando ADB falló'}", error=True)
        if result.stdout.strip():
            self.output_view.setPlainText(result.stdout)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_devices_changed(self, *_args: object) -> None:
        if self._device_service is not None:
            self._populate_devices(self._device_service.snapshot)

    def _on_refresh(self) -> None:
        if self._device_service is None:
            self._set_status("Sin servicio de detección de dispositivos.")
            return
        snapshot = self._device_service.scan()
        self._populate_devices(snapshot)
        count = len([d for d in snapshot.devices if d.transport == "adb"])
        self._set_status(f"Dispositivos ADB detectados: {count}.")

    def _on_run_shell(self) -> None:
        command = self.command_input.text().strip()
        if not command:
            self._set_status("Ingresá un comando de shell.", error=True)
            return
        try:
            result = self._service.shell(self._selected_serial(), command)
        except ValueError as exc:
            self._set_status(str(exc), error=True)
            return
        self._show_shell_result(result)

    def _on_screenshot(self) -> None:
        try:
            result = self._service.screenshot(self._selected_serial())
        except (RuntimeError, ValueError) as exc:
            self.screenshot_label.setText(f"Error: {exc}")
            self._set_status(str(exc), error=True)
            return
        self.screenshot_label.setText(
            f"Guardada: {result.path} ({result.size_bytes} bytes)"
        )
        pixmap = QPixmap(str(result.path))
        if not pixmap.isNull():
            self.screenshot_preview.setPixmap(
                pixmap.scaledToHeight(220, Qt.TransformationMode.SmoothTransformation)
            )
        self._set_status(f"Captura guardada en {result.rel_path}")

    def _on_tap(self) -> None:
        self._run_control(
            lambda: self._service.tap(
                self._selected_serial(), self.tap_x.value(), self.tap_y.value()
            )
        )

    def _on_swipe(self) -> None:
        self._run_control(
            lambda: self._service.swipe(
                self._selected_serial(),
                self.swipe_x1.value(),
                self.swipe_y1.value(),
                self.swipe_x2.value(),
                self.swipe_y2.value(),
                self.swipe_duration.value(),
            )
        )

    def _on_key(self) -> None:
        keycode = self.key_combo.currentText().strip()
        self._run_control(lambda: self._service.keyevent(self._selected_serial(), keycode))
