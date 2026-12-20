"""Pruebas de la sección Herramientas Android (shell ADB, captura y control).

Cubre:
- AndroidToolsService: comandos adb reales/argumentos, validaciones, errores,
  auditoría, captura PNG en HDD (attachments/screenshots), modo limitado.
- AndroidToolsView (pytest-qt offscreen): shell, errores visibles, captura con
  vista previa, controles tap/swipe/teclado, LimitedWarning y wiring en
  MainWindow.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

import pytest
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QLabel

from openmobile.adapters.commands import BinaryCommandResult, CommandResult
from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.storage import StorageManager
from openmobile.services.android_tools_service import AndroidToolsService
from openmobile.services.audit_service import AuditService
from openmobile.services.device_service import DeviceService
from openmobile.services.home_service import HomeService
from openmobile.ui.android_tools_view import AndroidToolsView


def _png_bytes() -> bytes:
    """PNG real generado con QImage para que QPixmap pueda previsualizarlo."""
    image = QImage(8, 8, QImage.Format.Format_RGB32)
    image.fill(QColor("#ff0000"))
    array = QByteArray()
    buffer = QBuffer(array)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, "PNG")
    buffer.close()
    return bytes(array)


PNG_BYTES = _png_bytes()


class RecordingRunner:
    """Registra las llamadas a adb y devuelve un resultado fijo."""

    def __init__(self, result: CommandResult | None = None) -> None:
        self.result = result or CommandResult(ok=True, stdout="ok\n")
        self.calls: list[list[str]] = []
        self.timeouts: list[float] = []

    def __call__(self, args: Sequence[str], *, timeout: float) -> CommandResult:
        self.calls.append(list(args))
        self.timeouts.append(timeout)
        return self.result


class RecordingBinaryRunner:
    """Registra las llamadas binarias a adb y devuelve bytes fijos."""

    def __init__(self, result: BinaryCommandResult | None = None) -> None:
        self.result = result or BinaryCommandResult(ok=True, stdout=PNG_BYTES)
        self.calls: list[list[str]] = []

    def __call__(self, args: Sequence[str], *, timeout: float) -> BinaryCommandResult:
        self.calls.append(list(args))
        return self.result


def _service(
    storage: StorageManager,
    db: SQLiteAdapter,
    *,
    runner: RecordingRunner | None = None,
    binary: RecordingBinaryRunner | None = None,
) -> AndroidToolsService:
    return AndroidToolsService(
        storage,
        AuditService(db),
        runner=runner or RecordingRunner(),
        binary_runner=binary or RecordingBinaryRunner(),
    )


# ----------------------------------------------------------------------
# Servicio
# ----------------------------------------------------------------------


def test_shell_uses_serial_and_logs_audit(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    runner = RecordingRunner(CommandResult(ok=True, stdout="Pixel 8\n"))
    service = _service(tmp_storage, db, runner=runner)

    result = service.shell("ABC123", "getprop ro.product.model")

    assert result.ok is True
    assert result.stdout == "Pixel 8\n"
    assert result.serial == "ABC123"
    assert runner.calls == [["adb", "-s", "ABC123", "shell", "getprop ro.product.model"]]
    assert runner.timeouts[0] > 0
    entries = AuditService(db).recent(5)
    assert any(
        entry.action == "android.shell" and entry.result == "ok" for entry in entries
    )


def test_shell_without_serial_and_validation(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    runner = RecordingRunner()
    service = _service(tmp_storage, db, runner=runner)

    service.shell(None, "ls /sdcard")
    assert runner.calls == [["adb", "shell", "ls /sdcard"]]

    with pytest.raises(ValueError, match="vacío"):
        service.shell(None, "   ")
    with pytest.raises(ValueError, match="Serial"):
        service.shell("serial con espacios", "id")
    with pytest.raises(ValueError, match="nulo"):
        service.shell(None, "echo \x00")


def test_shell_error_is_returned_and_audited(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    runner = RecordingRunner(CommandResult(ok=False, error="device offline"))
    service = _service(tmp_storage, db, runner=runner)

    result = service.shell("S1", "id")

    assert result.ok is False
    assert result.error == "device offline"
    entries = AuditService(db).recent(5)
    assert any(
        entry.action == "android.shell" and entry.result == "error" for entry in entries
    )


def test_input_helpers_build_adb_args(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    runner = RecordingRunner(CommandResult(ok=True, stdout=""))
    service = _service(tmp_storage, db, runner=runner)

    service.tap("S1", 100, 200)
    service.swipe("S1", 1, 2, 3, 4, 500)
    service.keyevent("S1", "KEYCODE_HOME")

    assert runner.calls == [
        ["adb", "-s", "S1", "shell", "input", "tap", "100", "200"],
        ["adb", "-s", "S1", "shell", "input", "swipe", "1", "2", "3", "4", "500"],
        ["adb", "-s", "S1", "shell", "input", "keyevent", "KEYCODE_HOME"],
    ]
    with pytest.raises(ValueError, match="coordenadas"):
        service.tap("S1", -1, 0)
    with pytest.raises(ValueError, match="duración"):
        service.swipe("S1", 0, 0, 1, 1, 0)
    with pytest.raises(ValueError, match="Keycode"):
        service.keyevent("S1", "HOME; rm -rf /")


def test_screenshot_saves_png_to_attachments(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    binary = RecordingBinaryRunner(BinaryCommandResult(ok=True, stdout=PNG_BYTES))
    service = _service(tmp_storage, db, binary=binary)

    result = service.screenshot("SER123")

    assert result.path.is_file()
    assert result.path.read_bytes() == PNG_BYTES
    assert result.path.parent == tmp_storage.paths.attachments_dir / "screenshots"
    assert result.rel_path == f"attachments/screenshots/{result.path.name}"
    assert result.size_bytes == len(PNG_BYTES)
    assert result.sha256 == hashlib.sha256(PNG_BYTES).hexdigest()
    assert binary.calls == [["adb", "-s", "SER123", "exec-out", "screencap", "-p"]]

    second = service.screenshot("SER123")
    assert second.path != result.path
    entries = AuditService(db).recent(10)
    assert any(
        entry.action == "android.screenshot" and entry.result == "ok" for entry in entries
    )


def test_screenshot_invalid_output_raises_without_saving(
    tmp_storage: StorageManager, db: SQLiteAdapter
) -> None:
    binary = RecordingBinaryRunner(
        BinaryCommandResult(ok=True, stdout=b"error: no devices/emulators found")
    )
    service = _service(tmp_storage, db, binary=binary)

    with pytest.raises(RuntimeError, match="PNG"):
        service.screenshot(None)
    assert not (tmp_storage.paths.attachments_dir / "screenshots").exists()

    failed = RecordingBinaryRunner(BinaryCommandResult(ok=False, error="device offline"))
    service_failed = _service(tmp_storage, db, binary=failed)
    with pytest.raises(RuntimeError, match="device offline"):
        service_failed.screenshot("S1")
    entries = AuditService(db).recent(10)
    assert any(
        entry.action == "android.screenshot" and entry.result == "error"
        for entry in entries
    )


def test_screenshot_limited_mode_blocked_without_dirs(
    limited_storage: StorageManager, db: SQLiteAdapter
) -> None:
    binary = RecordingBinaryRunner()
    service = _service(limited_storage, db, binary=binary)

    with pytest.raises(RuntimeError, match="Modo limitado"):
        service.screenshot("S1")

    assert binary.calls == []
    assert not limited_storage.paths.data_root.exists()


# ----------------------------------------------------------------------
# UI (pytest-qt offscreen)
# ----------------------------------------------------------------------


def test_ui_shell_runs_selected_device(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter, device_service: DeviceService
) -> None:
    runner = RecordingRunner(CommandResult(ok=True, stdout="Pixel 8\n"))
    view = AndroidToolsView(
        _service(tmp_storage, db, runner=runner), tmp_storage, device_service
    )
    qtbot.addWidget(view)

    view.device_combo.addItem("ABC123 · Pixel · device", "ABC123")
    view.device_combo.setCurrentIndex(view.device_combo.count() - 1)
    view.command_input.setText("getprop ro.product.model")
    qtbot.mouseClick(view.run_button, Qt.MouseButton.LeftButton)

    assert runner.calls == [["adb", "-s", "ABC123", "shell", "getprop ro.product.model"]]
    assert "Pixel 8" in view.output_view.toPlainText()
    assert "OK" in view.status_label.text()


def test_ui_empty_command_shows_error(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter, device_service: DeviceService
) -> None:
    runner = RecordingRunner()
    view = AndroidToolsView(
        _service(tmp_storage, db, runner=runner), tmp_storage, device_service
    )
    qtbot.addWidget(view)

    qtbot.mouseClick(view.run_button, Qt.MouseButton.LeftButton)

    assert runner.calls == []
    assert "comando" in view.status_label.text().lower()


def test_ui_shell_error_is_visible(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter, device_service: DeviceService
) -> None:
    runner = RecordingRunner(CommandResult(ok=False, error="device offline"))
    view = AndroidToolsView(
        _service(tmp_storage, db, runner=runner), tmp_storage, device_service
    )
    qtbot.addWidget(view)

    view.command_input.setText("id")
    qtbot.mouseClick(view.run_button, Qt.MouseButton.LeftButton)

    assert "device offline" in view.output_view.toPlainText()
    assert "Error" in view.status_label.text()


def test_ui_screenshot_saves_and_previews(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter, device_service: DeviceService
) -> None:
    binary = RecordingBinaryRunner(BinaryCommandResult(ok=True, stdout=PNG_BYTES))
    view = AndroidToolsView(
        _service(tmp_storage, db, binary=binary), tmp_storage, device_service
    )
    qtbot.addWidget(view)

    qtbot.mouseClick(view.screenshot_button, Qt.MouseButton.LeftButton)

    assert "Guardada:" in view.screenshot_label.text()
    assert "Captura guardada" in view.status_label.text()
    pixmap = view.screenshot_preview.pixmap()
    assert pixmap is not None and not pixmap.isNull()
    files = list((tmp_storage.paths.attachments_dir / "screenshots").glob("*.png"))
    assert len(files) == 1
    assert files[0].read_bytes() == PNG_BYTES


def test_ui_controls_send_commands(
    qtbot, tmp_storage: StorageManager, db: SQLiteAdapter, device_service: DeviceService
) -> None:
    runner = RecordingRunner(CommandResult(ok=True, stdout=""))
    view = AndroidToolsView(
        _service(tmp_storage, db, runner=runner), tmp_storage, device_service
    )
    qtbot.addWidget(view)

    view.tap_x.setValue(10)
    view.tap_y.setValue(20)
    qtbot.mouseClick(view.tap_button, Qt.MouseButton.LeftButton)
    assert runner.calls[-1] == ["adb", "shell", "input", "tap", "10", "20"]

    view.swipe_x1.setValue(1)
    view.swipe_y1.setValue(2)
    view.swipe_x2.setValue(3)
    view.swipe_y2.setValue(4)
    view.swipe_duration.setValue(500)
    qtbot.mouseClick(view.swipe_button, Qt.MouseButton.LeftButton)
    assert runner.calls[-1] == [
        "adb",
        "shell",
        "input",
        "swipe",
        "1",
        "2",
        "3",
        "4",
        "500",
    ]

    view.key_combo.setCurrentText("KEYCODE_BACK")
    qtbot.mouseClick(view.key_button, Qt.MouseButton.LeftButton)
    assert runner.calls[-1] == ["adb", "shell", "input", "keyevent", "KEYCODE_BACK"]
    assert "OK" in view.status_label.text()


def test_ui_limited_mode_warning_and_screenshot_disabled(
    qtbot,
    limited_storage: StorageManager,
    db: SQLiteAdapter,
    device_service: DeviceService,
) -> None:
    runner = RecordingRunner(CommandResult(ok=True, stdout="ok\n"))
    view = AndroidToolsView(
        _service(limited_storage, db, runner=runner), limited_storage, device_service
    )
    qtbot.addWidget(view)

    warning = view.findChild(QLabel, "LimitedWarning")
    assert warning is not None
    assert "Modo limitado" in warning.text()
    assert view.screenshot_button.isEnabled() is False
    assert view.run_button.isEnabled() is True

    view.command_input.setText("echo hola")
    qtbot.mouseClick(view.run_button, Qt.MouseButton.LeftButton)
    assert runner.calls == [["adb", "shell", "echo hola"]]
    assert not limited_storage.paths.data_root.exists()


def test_main_window_wires_android_tools_view(
    qtbot,
    tmp_storage: StorageManager,
    home_service: HomeService,
    device_service: DeviceService,
) -> None:
    from openmobile.ui.main_window import MainWindow

    window = MainWindow(tmp_storage, home_service, device_service=device_service)
    qtbot.addWidget(window)
    window.nav_list.setCurrentRow(5)
    view = window.views[5]

    assert isinstance(view, AndroidToolsView)
    assert view.findChild(QLabel, "StageBadge") is None
    assert view.findChild(QLabel, "MutedLabel") is not None
