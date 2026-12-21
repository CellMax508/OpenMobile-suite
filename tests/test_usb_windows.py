"""Pruebas del backend USB de Windows (openmobile/adapters/usb_windows.py).

Se ejecutan en Linux, por lo que todas las llamadas a ctypes/WinDLL se
mockean. Verifica:
- Nunca se importa pyudev.
- HardwareID parsing (VID/PID).
- Fabricante/producto desde el registro.
- Serial solo cuando include_serial=True.
- Filtro de dispositivos no-USB y sin VID/PID.
- Manejo de errores de SetupAPI.
"""

from __future__ import annotations

# El módulo solo debe importarse en tests; nunca importa pyudev.
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

import openmobile.adapters.usb_windows as uw
from openmobile.adapters.usb_windows import (
    WindowsUsbAdapter,
    WindowsUsbHotplugMonitor,
    _parse_vid_pid,
)

# ----------------------------------------------------------------------
# pyudev nunca importado
# ----------------------------------------------------------------------


def test_usb_windows_module_has_no_pyudev_import() -> None:
    """usb_windows.py no debe importar ni usar pyudev (solo menciona en docstrings)."""
    import ast

    source = Path(uw.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = {
        alias.asname or alias.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in node.names
    }
    assert "pyudev" not in imported
    # No debe haber ninguna llamada/atribución a pyudev en el código ejecutable.
    assert not any(
        isinstance(node, ast.Name) and node.id == "pyudev"
        or isinstance(node, ast.Attribute) and "pyudev" in node.attr
        for node in ast.walk(tree)
    )


def test_setuppi_is_none_on_non_windows() -> None:
    """Las DLL solo se cargan en Windows; en otros SO los módulos son None."""
    if sys.platform == "win32":
        assert uw._setuppi is not None
        assert uw._cfgmgr32 is not None
    else:
        assert uw._setuppi is None
        assert uw._cfgmgr32 is None


def test_usb_windows_module_is_not_pyudev_backed() -> None:
    """El adaptador de Windows no depende de pyudev ni de un contexto pyudev."""
    adapter = WindowsUsbAdapter()
    assert not hasattr(adapter, "context")
    # En Linux no podemos importar el módulo realmente bajo win32, pero la
    # clase WindowsUsbAdapter en sí no referencia pyudev en ningún lado.
    source = Path(uw.__file__).read_text(encoding="utf-8")
    assert "import pyudev" not in source
    assert "from pyudev" not in source


# ----------------------------------------------------------------------
# _parse_vid_pid
# ----------------------------------------------------------------------


def test_parse_vid_pid_typical() -> None:
    vid, pid = _parse_vid_pid("USB\\VID_05AC&PID_12A8\\5&1a2b3c&0&1")
    assert vid == "05ac"
    assert pid == "12a8"


def test_parse_vid_pid_uppercase() -> None:
    vid, pid = _parse_vid_pid("USB\\VID_0ABC&PID_DEF0\\0000")
    assert vid == "0abc"
    assert pid == "def0"


def test_parse_vid_pid_missing_fields() -> None:
    vid, pid = _parse_vid_pid("USB\\VID_05AC\\1234")
    assert vid == "05ac"
    assert pid is None

    vid, pid = _parse_vid_pid("USB\\PID_12A8\\1234")
    assert vid is None
    assert pid == "12a8"


def test_parse_vid_pid_empty_pid() -> None:
    vid, pid = _parse_vid_pid("USB\\VID_05AC&PID_\\1234")
    assert vid == "05ac"
    assert pid is None


def test_parse_vid_pid_non_usb() -> None:
    vid, pid = _parse_vid_pid("HID\\VID_05AC&PID_12A8\\0000")
    assert vid == "05ac"
    assert pid == "12a8"


# ----------------------------------------------------------------------
# Mock helpers para SetupAPI / CfgMgr32
# ----------------------------------------------------------------------


class _FakeHandle(int):
    pass


def _mock_setupapi(
    monkeypatch: pytest.MonkeyPatch,
    *,
    instance_ids: list[str],
    manufacturers: list[str | None],
    products: list[str | None],
    cm_get_device_id_results: list[int | None] | None = None,
    setupdi_classdevs_handle: int | None = None,
) -> SimpleNamespace:
    """Configura mocks de ctypes WinDLL para SetupAPI y CfgMgr32.

    Sustituye los módulos `_setuppi` / `_cfgmgr32` del módulo (None en Linux)
    por objetos mock para poder probar la lógica de enumeración sin Windows.

    Devuelve un namespace con los mocks instalados para inspección posterior.
    """
    # SetupDiGetClassDevsW -> handle o INVALID_HANDLE_VALUE.
    mock_classdevs = mock.MagicMock(return_value=setupdi_classdevs_handle if setupdi_classdevs_handle is not None else _FakeHandle(1))

    # SetupDiEnumDeviceInfo -> True mientras quede índice, False al final.
    enum_calls = {"n": 0}

    def enum_side_effect(handle, index, byref_ptr):
        if index < len(instance_ids):
            # El byref apunta a un SP_DEVINFO_DATA real; no modificamos nada.
            enum_calls["n"] += 1
            return True
        return False

    mock_enum = mock.MagicMock(side_effect=enum_side_effect)

    # CM_Get_Device_IDW devuelve el instance ID en el buffer.
    def cm_get_side_effect(dev_inst, buffer, buf_size, flags):
        i = cm_get_side_effect.call_count
        cm_get_side_effect.call_count += 1
        if i < len(instance_ids):
            instance_id = instance_ids[i]
            # Escribir en el buffer (ctypes crea_unicode_buffer tiene .value).
            try:
                buffer.value = instance_id
            except Exception:
                pass
            return 0  # CR_SUCCESS
        if cm_get_device_id_results and cm_get_device_id_results[i] == 0xCF:
            return 0xCF  # CR_BUFFER_SMALL
        return 1  # fallo

    cm_get_side_effect.call_count = 0
    mock_cm = mock.MagicMock(side_effect=cm_get_side_effect)

    # _get_device_property lee del registro; lo mockeamos directamente.
    # Como el mock recibe un int (no el DWORD mutable real), reemplazamos
    # la función entera por una que devuelve el valor según el índice de
    # dispositivo y la propiedad. El contador incrementa por llamada.
    counter = {"n": 0}

    def fake_get_property(device_info_set, device_info_data, property_code):
        idx = counter["n"]
        counter["n"] += 1
        device_index = idx // 2  # cada dispositivo pide 2 propiedades
        if property_code == 2:  # SPDRP_MANUFACTURER
            value = manufacturers[device_index] if device_index < len(manufacturers) else None
        else:  # SPDRP_DEVICEDESC
            value = products[device_index] if device_index < len(products) else None
        return value

    mock_destroy = mock.MagicMock(return_value=True)

    # Reemplazar las DLL reales (None en Linux) por mocks con los métodos.
    mock_setuppi = mock.MagicMock()
    mock_setuppi.SetupDiGetClassDevsW = mock_classdevs
    mock_setuppi.SetupDiEnumDeviceInfo = mock_enum
    mock_setuppi.SetupDiDestroyDeviceInfoList = mock_destroy

    mock_get_prop = mock.MagicMock(side_effect=fake_get_property)

    mock_cfgmgr = mock.MagicMock()
    mock_cfgmgr.CM_Get_Device_IDW = mock_cm

    monkeypatch.setattr(uw, "_setuppi", mock_setuppi)
    monkeypatch.setattr(uw, "_cfgmgr32", mock_cfgmgr)
    monkeypatch.setattr(uw, "_get_device_property", mock_get_prop)

    return SimpleNamespace(
        setuppi=mock_setuppi,
        cfgmgr=mock_cfgmgr,
        classdevs=mock_classdevs,
        enum=mock_enum,
        get_property=mock_get_prop,
        cm_get=mock_cm,
        destroy=mock_destroy,
    )


# ----------------------------------------------------------------------
# WindowsUsbAdapter.list_devices
# ----------------------------------------------------------------------


def test_list_devices_returns_usb_devices(monkeypatch: pytest.MonkeyPatch) -> None:
    _mocks = _mock_setupapi(
        monkeypatch,
        instance_ids=[
            "USB\\VID_05AC&PID_12A8\\SERIAL1",
            "USB\\VID_18D1&PID_4EE2\\SERIAL2",
        ],
        manufacturers=["Apple", "Google"],
        products=["iPhone", "Pixel"],
    )

    adapter = WindowsUsbAdapter()
    listing = adapter.list_devices(include_serial=False)

    assert listing.error is None
    assert len(listing.devices) == 2
    d0, d1 = listing.devices
    assert d0.vendor_id == "05ac"
    assert d0.product_id == "12a8"
    assert d0.manufacturer == "Apple"
    assert d0.product == "iPhone"
    assert d0.serial is None  # include_serial=False

    assert d1.vendor_id == "18d1"
    assert d1.product_id == "4ee2"
    assert d1.manufacturer == "Google"
    assert d1.product == "Pixel"
    assert d1.serial is None


def test_list_devices_include_serial(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_setupapi(
        monkeypatch,
        instance_ids=["USB\\VID_05AC&PID_12A8\\ABC123DEF"],
        manufacturers=["Apple"],
        products=["iPhone"],
    )

    adapter = WindowsUsbAdapter()
    listing = adapter.list_devices(include_serial=True)

    assert listing.error is None
    assert len(listing.devices) == 1
    assert listing.devices[0].serial == "ABC123DEF"


def test_list_devices_filters_non_usb_and_no_vid_pid(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_setupapi(
        monkeypatch,
        instance_ids=[
            "HID\\VID_046D&PID_C31C\\0000",  # no USB -> filtrado
            "USB\\VID_05AC\\SERIAL",         # sin PID -> filtrado
            "USB\\PID_12A8\\SERIAL",         # sin VID -> filtrado
            "USB\\VID_18D1&PID_4EE2\\SERIAL2",  # válido
        ],
        manufacturers=[None, None, None, "Google"],
        products=[None, None, None, "Pixel"],
    )

    adapter = WindowsUsbAdapter()
    listing = adapter.list_devices()

    assert listing.error is None
    assert len(listing.devices) == 1
    assert listing.devices[0].vendor_id == "18d1"
    assert listing.devices[0].product_id == "4ee2"


def test_list_devices_setupapi_failure_returns_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_setupapi(
        monkeypatch,
        instance_ids=[],
        manufacturers=[],
        products=[],
        setupdi_classdevs_handle=uw.INVALID_HANDLE_VALUE,
    )

    adapter = WindowsUsbAdapter()
    listing = adapter.list_devices()

    assert listing.error is not None
    assert "SetupAPI" in listing.error
    assert listing.devices == ()


def test_error_property_starts_none_and_cleared_on_list(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = WindowsUsbAdapter()
    assert adapter.error is None

    _mock_setupapi(
        monkeypatch,
        instance_ids=["USB\\VID_05AC&PID_12A8\\S1"],
        manufacturers=["Apple"],
        products=["iPhone"],
    )
    adapter.list_devices()
    assert adapter.error is None


# ----------------------------------------------------------------------
# WindowsUsbHotplugMonitor (polling)
# ----------------------------------------------------------------------


def test_hotplug_monitor_start_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = mock.MagicMock()
    monitor = WindowsUsbHotplugMonitor(adapter)

    assert monitor.active is False
    assert monitor.error is None

    result = monitor.start(lambda: None)
    assert result is True
    assert monitor.active is True

    monitor.stop()
    assert monitor.active is False


# ----------------------------------------------------------------------
# create_usb_adapter / create_usb_hotplug factories
# ----------------------------------------------------------------------


def test_create_usb_adapter_returns_windows_impl_on_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.platform", "win32")
    # Reevaluar is_windows del módulo factory.
    import openmobile.adapters.usb_adapter as ua

    monkeypatch.setattr(ua, "is_windows", lambda: True)
    adapter = ua.create_usb_adapter()
    assert isinstance(adapter, WindowsUsbAdapter)
    assert "pyudev" not in type(adapter).__module__


def test_create_usb_adapter_returns_linux_impl_on_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    import openmobile.adapters.usb_adapter as ua

    monkeypatch.setattr(ua, "is_windows", lambda: False)
    adapter = ua.create_usb_adapter()
    assert isinstance(adapter, ua.UsbAdapter)
    assert not isinstance(adapter, WindowsUsbAdapter)


def test_create_usb_hotplug_returns_windows_impl_on_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    import openmobile.adapters.usb_adapter as ua

    monkeypatch.setattr(ua, "is_windows", lambda: True)
    adapter = mock.MagicMock()
    monitor = ua.create_usb_hotplug(adapter)
    assert isinstance(monitor, WindowsUsbHotplugMonitor)


def test_create_usb_hotplug_returns_linux_impl_on_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    import openmobile.adapters.usb_adapter as ua

    monkeypatch.setattr(ua, "is_windows", lambda: False)
    adapter = mock.MagicMock()
    monitor = ua.create_usb_hotplug(adapter)
    assert isinstance(monitor, ua.UsbHotplugMonitor)
    assert not isinstance(monitor, WindowsUsbHotplugMonitor)


