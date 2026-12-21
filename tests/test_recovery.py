"""Pruebas del módulo de recuperación/desbrickeo asistido.

Todos los comandos se simulan con ``RecordingRunner``; nunca se ejecuta
hardware real ni se simula éxito en producción.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from openmobile.adapters.commands import CommandResult
from openmobile.adapters.recovery import (
    AdbRecoveryBackend,
    DownloadRecoveryBackend,
    EdlRecoveryBackend,
    FastbootRecoveryBackend,
    IosRecoveryBackend,
)
from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.device import DetectedDevice
from openmobile.core.recovery.models import (
    RecoveryCapabilityState,
    RecoveryMode,
)
from openmobile.core.recovery.profiles import (
    MANUFACTURER_PROFILES,
    capability_matrix,
    classify_recovery_mode,
    profile_for_vid_pid,
)
from openmobile.services.audit_service import AuditService
from openmobile.services.device_service import DeviceService
from openmobile.services.recovery_service import RecoveryService


class RecordingRunner:
    """Ejecutor falso que registra los argumentos y devuelve un resultado fijo."""

    def __init__(self, result: CommandResult | None = None) -> None:
        self.result = result or CommandResult(ok=True, stdout="OKAY")
        self.calls: list[list[str]] = []
        self.timeouts: list[float] = []

    def __call__(self, args: list[str], *, timeout: float) -> CommandResult:
        self.calls.append(list(args))
        self.timeouts.append(timeout)
        return self.result


def _make_service(
    db: SQLiteAdapter,
    device_service: DeviceService,
    runner: RecordingRunner,
    monkeypatch: pytest.MonkeyPatch,
    available: tuple[str, ...] = ("adb", "fastboot", "heimdall", "qdl"),
) -> RecoveryService:
    import shutil

    def fake_which(name: str) -> str | None:
        return f"/usr/bin/{name}" if name in available else None

    monkeypatch.setattr(shutil, "which", fake_which)
    return RecoveryService(
        device_service=device_service,
        audit=AuditService(db),
        adb=AdbRecoveryBackend(),
        fastboot=FastbootRecoveryBackend(),
        edl=EdlRecoveryBackend(),
        download=DownloadRecoveryBackend(),
        ios=IosRecoveryBackend(),
        runner=runner,
    )


def _device(
    *,
    transport: str = "fastboot",
    state: str = "fastboot",
    vid: str = "18d1",
    pid: str = "4ee2",
    manufacturer: str = "Google",
    model: str = "Pixel",
    product: str = "fastboot",
    serial: str = "SERIAL123",
) -> DetectedDevice:
    return DetectedDevice(
        transport=transport,
        state=state,
        serial=serial,
        vendor_id=vid,
        product_id=pid,
        manufacturer=manufacturer,
        model=model,
        product=product,
    )


@pytest.mark.parametrize(
    ("transport", "vid", "pid", "product", "expected"),
    [
        ("adb", "18d1", "4ee2", "device", RecoveryMode.ANDROID_RECOVERY),
        ("fastboot", None, None, None, RecoveryMode.ANDROID_FASTBOOT),
        ("usb", "05c6", "9008", "qhsusb_dload", RecoveryMode.ANDROID_EDL),
        ("usb", "0e8d", "2000", "preloader", RecoveryMode.ANDROID_EDL),
        ("usb", "1e2d", "0057", "usb", RecoveryMode.ANDROID_EDL),
        ("usb", "04e8", "685d", "download", RecoveryMode.ANDROID_DOWNLOAD),
        ("usb", "1004", "613e", "download", RecoveryMode.ANDROID_DOWNLOAD),
        ("usb", "05ac", "1227", "DFU", RecoveryMode.IOS_DFU),
        ("usb", "05ac", "1227", "iPhone recovery", RecoveryMode.IOS_RECOVERY),
        ("usb", "1234", "5678", "desconocido", RecoveryMode.UNKNOWN),
    ],
)
def test_classify_recovery_mode(
    transport: str,
    vid: str | None,
    pid: str | None,
    product: str | None,
    expected: RecoveryMode,
) -> None:
    assert classify_recovery_mode(transport, vid, pid, product) == expected


def test_profiles_cover_all_known_android_vendors_without_faking_verified() -> None:
    # Cualquier VID Android conocido tiene perfil exacto o comodín.
    for vid in ("0421", "04e8", "0b05", "12d1", "18d1", "19d2", "2717", "2a96", "2ae5"):
        assert profile_for_vid_pid(vid, "ffff") is not None
    assert profile_for_vid_pid("05ac", "9999") is not None
    assert profile_for_vid_pid("ffff", "ffff") is None

    # El perfil comodín genérico solo ofrece capacidades Android genéricas.
    huawei = profile_for_vid_pid("12d1", "1234")
    assert huawei is not None
    assert huawei.vendor == "Huawei"
    assert RecoveryMode.ANDROID_FASTBOOT in huawei.capabilities
    assert RecoveryMode.ANDROID_RECOVERY in huawei.capabilities

    # No se declara nada como "verificado" con hardware sin verificación real.
    for profile in MANUFACTURER_PROFILES.values():
        for capability in profile.capabilities.values():
            assert capability.state != RecoveryCapabilityState.VERIFICADO


def test_capability_matrix_unknown_returns_empty() -> None:
    assert capability_matrix("ffff", "ffff") == ()


def test_diagnose_fastboot_plan(db: SQLiteAdapter, device_service: DeviceService, monkeypatch) -> None:
    service = _make_service(db, device_service, RecordingRunner(), monkeypatch)
    plan = service.diagnose(_device())

    assert plan.device_profile.recovery_mode == RecoveryMode.ANDROID_FASTBOOT
    assert plan.device_profile.vendor == "Google"
    assert plan.can_recover is True
    assert plan.requires_external_tool is False
    assert plan.capabilities[0].state == RecoveryCapabilityState.DEFINIDO
    assert "FRP" in plan.warning
    assert "nunca saltea FRP" in plan.warning


def test_diagnose_unknown_vendor_falls_back_to_generic_android(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch
) -> None:
    service = _make_service(db, device_service, RecordingRunner(), monkeypatch)
    plan = service.diagnose(_device(vid="ffff", pid="eeee", manufacturer=None, product="fastboot"))

    assert plan.device_profile.vendor is None
    assert plan.device_profile.recovery_mode == RecoveryMode.ANDROID_FASTBOOT
    assert plan.can_recover is True
    assert plan.capabilities[0].state == RecoveryCapabilityState.DEFINIDO


def test_diagnose_mediatel_guide_only(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch
) -> None:
    service = _make_service(db, device_service, RecordingRunner(), monkeypatch)
    plan = service.diagnose(
        _device(vid="0e8d", pid="2000", manufacturer="MediaTek", product="preloader")
    )

    assert plan.device_profile.recovery_mode == RecoveryMode.ANDROID_EDL
    assert plan.can_recover is False
    assert plan.capabilities[0].state == RecoveryCapabilityState.SOLO_GUIA
    assert any("guía" in step for step in plan.steps)


def test_diagnose_ios_is_guide_only(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch
) -> None:
    service = _make_service(db, device_service, RecordingRunner(), monkeypatch)
    plan = service.diagnose(
        _device(
            transport="usb",
            state="dfu",
            vid="05ac",
            pid="1227",
            manufacturer="Apple",
            model="iPhone",
            product="DFU",
        )
    )

    assert plan.device_profile.recovery_mode == RecoveryMode.IOS_DFU
    assert plan.can_recover is False
    assert any("guía" in step for step in plan.steps)
    assert "bloqueo de activación" in plan.warning


def test_execute_flash_requires_typed_confirmation(
    db: SQLiteAdapter,
    device_service: DeviceService,
    monkeypatch,
    tmp_path: Path,
) -> None:
    runner = RecordingRunner()
    service = _make_service(db, device_service, runner, monkeypatch)
    image = tmp_path / "boot.img"
    image.write_bytes(b"imagen")
    plan = service.diagnose(_device())
    seen: list[str] = []

    result = service.execute(
        plan,
        "flash",
        lambda expected: seen.append(expected) and False,
        serial="SERIAL123",
        image_path=str(image),
        partition="boot",
    )

    assert result.result == "cancelled"
    assert runner.calls == []
    assert seen == ["CONFIRMAR RECUPERACION SERIAL123"]
    entry = AuditService(db).recent(1)[0]
    assert entry.action == "recovery_execute"
    assert entry.result == "cancelled"


def test_execute_fastboot_flash_builds_exact_command_and_audits(
    db: SQLiteAdapter,
    device_service: DeviceService,
    monkeypatch,
    tmp_path: Path,
) -> None:
    runner = RecordingRunner(CommandResult(ok=True, stdout="Finished"))
    service = _make_service(db, device_service, runner, monkeypatch)
    image = tmp_path / "boot.img"
    image.write_bytes(b"imagen")
    plan = service.diagnose(_device())
    confirmed: list[str] = []

    result = service.execute(
        plan,
        "flash",
        lambda expected: confirmed.append(expected) or True,
        serial="SERIAL123",
        image_path=str(image),
        partition="boot",
    )

    assert result.ok is True
    assert confirmed == ["CONFIRMAR RECUPERACION SERIAL123"]
    assert runner.calls == [["fastboot", "-s", "SERIAL123", "flash", "boot", str(image)]]
    assert runner.timeouts == [600.0]
    entry = AuditService(db).recent(1)[0]
    assert entry.action == "recovery_execute"
    assert entry.result == "ok"
    assert entry.details is not None
    assert "imagen=" in entry.details


def test_execute_missing_file_fails_before_confirmation(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch, tmp_path: Path
) -> None:
    runner = RecordingRunner()
    service = _make_service(db, device_service, runner, monkeypatch)
    plan = service.diagnose(_device())
    called = False

    def confirm(_: str) -> bool:
        nonlocal called
        called = True
        return True

    result = service.execute(
        plan,
        "flash",
        confirm,
        serial="SERIAL123",
        image_path=str(tmp_path / "no-existe.img"),
        partition="boot",
    )

    assert result.ok is False
    assert "no existe" in (result.details or "")
    assert called is False
    assert runner.calls == []


def test_execute_missing_tool_returns_error_without_running(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch, tmp_path: Path
) -> None:
    runner = RecordingRunner()
    service = _make_service(db, device_service, runner, monkeypatch, available=("adb",))
    image = tmp_path / "boot.img"
    image.write_bytes(b"imagen")
    plan = service.diagnose(_device())

    assert plan.can_recover is False
    assert "no disponible" in plan.warning
    result = service.execute(
        plan,
        "flash",
        lambda _: True,
        serial="SERIAL123",
        image_path=str(image),
        partition="boot",
    )

    assert result.ok is False
    assert "no disponible" in (result.details or "")
    assert runner.calls == []


def test_execute_adb_sideload_and_reboot_commands(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch, tmp_path: Path
) -> None:
    runner = RecordingRunner()
    service = _make_service(db, device_service, runner, monkeypatch)
    device = _device(transport="adb", state="recovery", product="device")
    plan = service.diagnose(device)
    assert plan.device_profile.recovery_mode == RecoveryMode.ANDROID_RECOVERY

    zip_file = tmp_path / "ota.zip"
    zip_file.write_bytes(b"zip")
    result = service.execute(
        plan,
        "sideload",
        lambda _: True,
        serial="SERIAL123",
        zip_path=str(zip_file),
    )
    assert result.ok is True
    assert runner.calls[-1] == ["adb", "-s", "SERIAL123", "sideload", str(zip_file)]

    result_reboot = service.execute(plan, "reboot", lambda _: True, serial="SERIAL123")
    assert result_reboot.ok is True
    assert runner.calls[-1] == ["adb", "-s", "SERIAL123", "reboot", "recovery"]


def test_execute_adb_wipe_is_rejected(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch
) -> None:
    runner = RecordingRunner()
    service = _make_service(db, device_service, runner, monkeypatch)
    plan = service.diagnose(_device(transport="adb", state="recovery", product="device"))
    called = False

    def confirm(_: str) -> bool:
        nonlocal called
        called = True
        return True

    result = service.execute(plan, "wipe", confirm, serial="SERIAL123")
    assert result.ok is False
    assert "wipe" in (result.details or "")
    assert called is False
    assert runner.calls == []


def test_execute_fastboot_wipe_and_unlock_commands(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch
) -> None:
    runner = RecordingRunner()
    service = _make_service(db, device_service, runner, monkeypatch)
    plan = service.diagnose(_device())

    wipe = service.execute(plan, "wipe", lambda _: True, serial="SERIAL123")
    assert wipe.ok is True
    assert runner.calls[-1] == ["fastboot", "-s", "SERIAL123", "-w"]

    unlock = service.execute(plan, "unlock", lambda _: True, serial="SERIAL123")
    assert unlock.ok is True
    assert runner.calls[-1] == ["fastboot", "-s", "SERIAL123", "flashing", "unlock"]


def test_execute_edl_qdl_builds_command(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch, tmp_path: Path
) -> None:
    runner = RecordingRunner()
    service = _make_service(db, device_service, runner, monkeypatch)
    plan = service.diagnose(
        _device(
            transport="usb",
            state="edl",
            vid="05c6",
            pid="9008",
            manufacturer="Qualcomm",
            product="qhsusb_dload",
        )
    )
    assert plan.can_recover is True
    programmer = tmp_path / "prog_firehose.mbn"
    raw = tmp_path / "rawprogram0.xml"
    programmer.write_bytes(b"prog")
    raw.write_text("<xml/>", encoding="utf-8")

    result = service.execute(
        plan,
        "flash",
        lambda _: True,
        serial="SERIAL123",
        xml_programmer=str(programmer),
        raw_program=str(raw),
    )

    assert result.ok is True
    assert runner.calls[-1] == ["qdl", str(programmer), str(raw)]


def test_execute_download_heimdall_builds_command(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch, tmp_path: Path
) -> None:
    runner = RecordingRunner()
    service = _make_service(db, device_service, runner, monkeypatch)
    plan = service.diagnose(
        _device(
            transport="usb",
            state="download",
            vid="04e8",
            pid="685d",
            manufacturer="Samsung",
            model="Galaxy",
            product="download",
        )
    )
    assert plan.device_profile.recovery_mode == RecoveryMode.ANDROID_DOWNLOAD
    assert plan.can_recover is True
    image = tmp_path / "boot.img"
    image.write_bytes(b"imagen")

    result = service.execute(
        plan,
        "flash",
        lambda _: True,
        serial="SERIAL123",
        image_path=str(image),
        partition="boot",
    )

    assert result.ok is True
    assert runner.calls[-1] == ["heimdall", "flash", "--BOOT", str(image)]


def test_execute_ios_and_mediatel_are_refused(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch
) -> None:
    runner = RecordingRunner()
    service = _make_service(db, device_service, runner, monkeypatch)
    ios_plan = service.diagnose(
        _device(
            transport="usb",
            state="dfu",
            vid="05ac",
            pid="1227",
            manufacturer="Apple",
            model="iPhone",
            product="DFU",
        )
    )
    ios_result = service.execute(ios_plan, "flash", lambda _: True, serial="SERIAL123")
    assert ios_result.ok is False
    assert "guía" in (ios_result.details or "")

    mtk_plan = service.diagnose(
        _device(
            transport="usb",
            state="preloader",
            vid="0e8d",
            pid="2000",
            manufacturer="MediaTek",
            model="MTK",
            product="preloader",
        )
    )
    mtk_result = service.execute(mtk_plan, "flash", lambda _: True, serial="SERIAL123")
    assert mtk_result.ok is False
    assert "guía" in (mtk_result.details or "")
    assert runner.calls == []


def test_frp_status_is_diagnostic_only(
    db: SQLiteAdapter, device_service: DeviceService, monkeypatch
) -> None:
    runner = RecordingRunner()
    service = _make_service(db, device_service, runner, monkeypatch)
    device = _device(transport="adb", state="device", product="device")
    assert service.frp_status(device) == "desconocido"
    plan = service.diagnose(device)
    assert "nunca saltea FRP" in plan.warning
    # No existe ninguna acción de bypass en las acciones destructivas conocidas.
    assert not any("frp" in action for action in service._DESTRUCTIVE_ACTIONS)
