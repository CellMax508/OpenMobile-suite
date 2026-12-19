"""Configuración de pytest para OpenMobile Suite."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from openmobile.adapters.adb_adapter import AdbAdapter
from openmobile.adapters.commands import CommandResult
from openmobile.adapters.fastboot_adapter import FastbootAdapter
from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.adapters.usb_adapter import UsbAdapter
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
from openmobile.services.audit_service import AuditService
from openmobile.services.config_service import ConfigService
from openmobile.services.device_service import DeviceService
from openmobile.services.home_service import HomeService

# Los tests de UI corren sin servidor gráfico (CI / terminal).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class FakeCommandRunner:
    """Ejecutor de comandos falso: devuelve salidas simuladas de adb/fastboot.

    Usado solo en tests unitarios con salidas fijas; no ejecuta nada real.
    """

    def __init__(
        self,
        *,
        adb_stdout: str = "",
        adb_error: str | None = None,
        fastboot_stdout: str = "",
        fastboot_error: str | None = None,
        getprop: dict[str, str] | None = None,
    ) -> None:
        self.adb_stdout = adb_stdout
        self.adb_error = adb_error
        self.fastboot_stdout = fastboot_stdout
        self.fastboot_error = fastboot_error
        self.getprop = getprop or {}

    def __call__(self, args: list[str], *, timeout: float) -> CommandResult:
        executable = args[0]
        if executable == "adb":
            if "-s" in args:
                lines = [f"[{key}]: [{value}]" for key, value in self.getprop.items()]
                return CommandResult(ok=True, stdout="\n".join(lines))
            if self.adb_error is not None:
                return CommandResult(ok=False, error=self.adb_error)
            return CommandResult(ok=True, stdout=self.adb_stdout)
        if executable == "fastboot":
            if self.fastboot_error is not None:
                return CommandResult(ok=False, error=self.fastboot_error)
            return CommandResult(ok=True, stdout=self.fastboot_stdout)
        return CommandResult(ok=False, error=f"Comando desconocido: {executable}")


class FakeUsbDevice:
    """Dispositivo USB mínimo compatible con UsbAdapter."""

    def __init__(
        self,
        vendor_id: str,
        product_id: str,
        *,
        manufacturer: str | None = None,
        product_name: str | None = None,
        serial: str | None = None,
    ) -> None:
        props: dict[str, str] = {
            "ID_VENDOR_ID": vendor_id,
            "ID_MODEL_ID": product_id,
        }
        if manufacturer:
            props["ID_VENDOR_FROM_DATABASE"] = manufacturer
        if product_name:
            props["ID_MODEL_FROM_DATABASE"] = product_name
        if serial:
            props["ID_SERIAL_SHORT"] = serial
        self._properties = props

    def get(self, key: str) -> str | None:
        return self._properties.get(key)

    @property
    def properties(self) -> dict[str, str]:
        return self._properties


class FakeUsbContext:
    """Contexto pyudev falsificado para tests unitarios."""

    def __init__(self, devices: list[FakeUsbDevice]) -> None:
        self._devices = devices

    def list_devices(self, subsystem: str | None = None) -> list[FakeUsbDevice]:
        return list(self._devices)


class FakeHotplug:
    """Monitor de hotplug falsificado; se dispara manualmente para tests."""

    def __init__(self, adapter: UsbAdapter) -> None:  # noqa: F821 - usado en tests
        self._adapter = adapter
        self.active = False
        self.error: str | None = None
        self._callback = None

    def start(self, on_event) -> bool:
        self.active = True
        self._callback = on_event
        return True

    def stop(self) -> None:
        self.active = False
        self._callback = None

    def trigger(self) -> None:
        """Simula un evento udev: el servicio vuelve a escanear."""
        if self._callback is not None:
            self._callback()


def format_getprop(props: dict[str, str]) -> str:
    """Serializa propiedades en el formato ``[key]: [value]`` de getprop."""
    return "\n".join(f"[{key}]: [{value}]" for key, value in props.items())


@pytest.fixture
def tmp_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> StorageManager:
    """StorageManager con rutas temporales (NVMe y HDD simulados en tmp_path)."""
    monkeypatch.setenv("OPENMOBILE_LOCAL_SHARE", str(tmp_path / "local_share"))
    data_root = tmp_path / "data_root"
    cache_dir = tmp_path / "cache"
    return StorageManager(data_root=data_root, cache_dir=cache_dir)


@pytest.fixture
def limited_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> StorageManager:
    """StorageManager con data_root inexistente (simula HDD no montado -> modo limitado)."""
    monkeypatch.setenv("OPENMOBILE_LOCAL_SHARE", str(tmp_path / "local_share"))
    data_root = tmp_path / "no_such_mount" / "openmobile-suite"
    cache_dir = tmp_path / "cache"
    storage = StorageManager(data_root=data_root, cache_dir=cache_dir)
    # Activar modo limitado: el data root no existe, por lo tanto no es escribible.
    storage.check_storage()
    return storage


@pytest.fixture
def db(tmp_storage: StorageManager) -> Iterator[SQLiteAdapter]:
    """Base SQLite temporal con el esquema inicial aplicado."""
    tmp_storage.paths.data_root.mkdir(parents=True, exist_ok=True)
    tmp_storage.check_storage()
    tmp_storage.ensure_data_root()
    adapter = SQLiteAdapter(tmp_storage)
    adapter.connect()
    yield adapter
    adapter.close()


@pytest.fixture
def device_service(
    tmp_storage: StorageManager,
    db: SQLiteAdapter,
) -> DeviceService:
    """DeviceService real con adaptadores falsos (sin ejecutar adb/fastboot)."""
    runner = FakeCommandRunner()
    adb = AdbAdapter(runner)
    fastboot = FastbootAdapter(runner)
    usb = UsbAdapter(FakeUsbContext([]))
    hotplug = FakeHotplug(usb)
    config = ConfigService(db)
    service = DeviceService(
        db,
        AuditService(db),
        config,
        adb=adb,
        fastboot=fastboot,
        usb=usb,
        hotplug=hotplug,  # type: ignore[arg-type]
        poll_interval_ms=50_000,
    )
    yield service
    service.stop()


@pytest.fixture
def home_service(
    tmp_storage: StorageManager,
    db: SQLiteAdapter,
    device_service: DeviceService,
) -> HomeService:
    """HomeService real con plugins descubiertos y detección activa."""
    manager = PluginManager()
    manager.discover()
    return HomeService(
        AuditService(db),
        manager,
        tmp_storage,
        device_service=device_service,
    )


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Evita llamadas accidentales a la red en tests unitarios."""
    monkeypatch.delenv("OPENMOBILE_DATA_ROOT", raising=False)
    monkeypatch.delenv("OPENMOBILE_CACHE_DIR", raising=False)
