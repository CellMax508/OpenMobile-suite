"""Backend USB para Windows mediante SetupAPI y CfgMgr32 a través de ctypes.

Lee VID/PID del HardwareID de la instancia del dispositivo
(``USB\\VID_xxxx&PID_xxxx\\...``), fabricante/producto del registro y el serial
solo cuando el usuario lo ha autorizado (``include_serial=True``).

Nunca importa ``pyudev``. Está diseñado para importarse solo en Windows
(``sys.platform == "win32``).
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wtypes
from typing import Any

from openmobile.adapters.usb_interface import UsbAdapter
from openmobile.core.device import UsbDeviceInfo, UsbListing
from openmobile.core.platform_support import is_windows
from openmobile.core.vendors import normalize_vendor_id


class GUID(ctypes.Structure):
    """Estructura GUID de Windows (clase CLSID/IID)."""

    _fields_ = [
        ("Data1", wtypes.DWORD),
        ("Data2", wtypes.WORD),
        ("Data3", wtypes.WORD),
        ("Data4", wtypes.BYTE * 8),
    ]


# ---------------------------------------------------------------------------
# Constantes de SetupAPI
# ---------------------------------------------------------------------------

DIGCF_DEFAULT = 0x00000001
DIGCF_PRESENT = 0x00000002
DIGCF_DEVICEINTERFACE = 0x00000010
DIGCF_ALLCLASSES = 0x00000004

SPDRP_DEVICEDESC = 0x00000000
SPDRP_HARDWAREID = 0x00000001
SPDRP_MANUFACTURER = 0x00000002
SPDRP_SERVICE = 0x00000004

INVALID_HANDLE_VALUE = wtypes.HANDLE(-1).value


# GUID_DEVCLASS_USB = {36FC9E60-C465-11CF-8056-444553540000}
GUID_DEVCLASS_USB = GUID(
    0x36FC9E60, 0xC465, 0x11CF,
    (0x80, 0x56, 0x44, 0x45, 0x53, 0x54, 0x00, 0x00),
)


class SP_DEVINFO_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wtypes.DWORD),
        ("ClassGuid", GUID),
        ("DevInst", wtypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


# ---------------------------------------------------------------------------
# Carga de librerías y prototipos de API (solo en Windows).
# En Linux se deja como None para poder importar y probar el módulo sin
# ctypes.WinDLL (inexistente fuera de Windows).
# ---------------------------------------------------------------------------

if is_windows():
    _setuppi = ctypes.WinDLL("setupapi.dll", use_last_error=True)  # type: ignore[attr-defined]
    _cfgmgr32 = ctypes.WinDLL("cfgmgr32.dll", use_last_error=True)  # type: ignore[attr-defined]

    _setuppi.SetupDiGetClassDevsW.restype = wtypes.HANDLE
    _setuppi.SetupDiGetClassDevsW.argtypes = [
        ctypes.POINTER(GUID),
        ctypes.c_wchar_p,
        wtypes.HWND,
        wtypes.DWORD,
    ]

    _setuppi.SetupDiEnumDeviceInfo.restype = wtypes.BOOL
    _setuppi.SetupDiEnumDeviceInfo.argtypes = [
        wtypes.HANDLE,
        wtypes.DWORD,
        ctypes.POINTER(SP_DEVINFO_DATA),
    ]

    _setuppi.SetupDiGetDeviceRegistryPropertyW.restype = wtypes.BOOL
    _setuppi.SetupDiGetDeviceRegistryPropertyW.argtypes = [
        wtypes.HANDLE,
        ctypes.POINTER(SP_DEVINFO_DATA),
        wtypes.DWORD,
        wtypes.DWORD,
        wtypes.PBYTE,
        wtypes.DWORD,
        ctypes.POINTER(wtypes.DWORD),
    ]

    _setuppi.SetupDiDestroyDeviceInfoList.restype = wtypes.BOOL
    _setuppi.SetupDiDestroyDeviceInfoList.argtypes = [wtypes.HANDLE]

    _cfgmgr32.CM_Get_Device_IDW.restype = wtypes.DWORD
    _cfgmgr32.CM_Get_Device_IDW.argtypes = [
        wtypes.DWORD,
        ctypes.c_wchar_p,
        wtypes.DWORD,
        wtypes.DWORD,
    ]
else:
    _setuppi = None
    _cfgmgr32 = None


def _get_device_property(
    device_info_set: wtypes.HANDLE,
    device_info_data: SP_DEVINFO_DATA,
    property_code: int,
) -> str | None:
    """Lee una propiedad de cadena del registro del dispositivo."""
    buf_size = wtypes.DWORD(0)
    # Primera llamada para obtener el tamaño necesario.
    _setuppi.SetupDiGetDeviceRegistryPropertyW(
        device_info_set,
        ctypes.byref(device_info_data),
        property_code,
        None,
        None,
        0,
        ctypes.byref(buf_size),
    )
    if buf_size.value == 0:
        return None
    buffer = ctypes.create_unicode_buffer(buf_size.value // 2 + 1)
    if not _setuppi.SetupDiGetDeviceRegistryPropertyW(
        device_info_set,
        ctypes.byref(device_info_data),
        property_code,
        None,
        ctypes.cast(buffer, wtypes.PBYTE),
        buf_size,
        None,
    ):
        return None
    return buffer.value


def _parse_vid_pid(hardware_id: str) -> tuple[str | None, str | None]:
    """Extrae VID y PID de un HardwareID como ``USB\\VID_05AC&PID_12A8\\...``.

    El VID y el PID pueden venir en el mismo token separados por ``&``
    (``VID_05AC&PID_12A8``) o en tokens independientes.
    """
    vid: str | None = None
    pid: str | None = None
    for token in hardware_id.split("\\"):
        upper = token.upper()
        for sub in upper.split("&"):
            if sub.startswith("VID_"):
                vid = normalize_vendor_id(sub[4:])
            elif sub.startswith("PID_"):
                raw = sub[4:]
                if raw:
                    pid = raw.zfill(4).lower()
    return vid, pid


class WindowsUsbAdapter:
    """Enumeración USB en Windows vía SetupAPI.

    Nunca importa pyudev. Obtiene VID/PID del HardwareID del dispositivo y
    lee fabricante/producto desde el registro. El serial solo se incluye si
    ``include_serial`` es True.
    """

    def __init__(self) -> None:
        self._error: str | None = None

    @property
    def error(self) -> str | None:
        return self._error

    def list_devices(self, *, include_serial: bool = False) -> UsbListing:
        """Enumera dispositivos USB conectados en Windows."""
        self._error = None
        device_info_set = _setuppi.SetupDiGetClassDevsW(
            ctypes.byref(GUID_DEVCLASS_USB),
            None,
            None,
            DIGCF_PRESENT | DIGCF_DEVICEINTERFACE,
        )
        if device_info_set == INVALID_HANDLE_VALUE:
            self._error = "SetupAPI no disponible para enumerar USB"
            return UsbListing(error=self._error)

        devices: list[UsbDeviceInfo] = []
        index = 0
        try:
            while True:
                device_info_data = SP_DEVINFO_DATA()
                device_info_data.cbSize = ctypes.sizeof(SP_DEVINFO_DATA)
                if not _setuppi.SetupDiEnumDeviceInfo(
                    device_info_set, index, ctypes.byref(device_info_data)
                ):
                    break
                index += 1

                # Hardware ID del dispositivo (instance ID).
                instance_id = _get_device_id(device_info_data.DevInst)
                if not instance_id or not instance_id.upper().startswith("USB\\"):
                    continue

                vid, pid = _parse_vid_pid(instance_id)
                if not vid or not pid:
                    continue

                manufacturer = _get_device_property(
                    device_info_set, device_info_data, SPDRP_MANUFACTURER
                )
                product = _get_device_property(
                    device_info_set, device_info_data, SPDRP_DEVICEDESC
                )

                serial = None
                if include_serial:
                    serial = instance_id.split("\\")[-1] if "\\" in instance_id else None

                devices.append(
                    UsbDeviceInfo(
                        vendor_id=vid,
                        product_id=pid,
                        bus=None,
                        device_number=None,
                        manufacturer=manufacturer,
                        product=product,
                        serial=serial,
                    )
                )
        finally:
            _setuppi.SetupDiDestroyDeviceInfoList(device_info_set)

        return UsbListing(devices=tuple(devices))


def _get_device_id(dev_inst: int) -> str | None:
    """Devuelve el ID de instancia del dispositivo (p. ej. USB\\VID_...\\...)."""
    buf_size = wtypes.DWORD(260)
    for _attempt in range(3):
        buffer = ctypes.create_unicode_buffer(buf_size.value)
        result = _cfgmgr32.CM_Get_Device_IDW(
            dev_inst, buffer, buf_size, 0
        )
        if result == 0:  # CR_SUCCESS
            return buffer.value
        if result != 0xCF:  # CR_BUFFER_SMALL
            return None
        buf_size.value = min(buf_size.value * 2, 4096)
    return None


class WindowsUsbHotplugMonitor:
    """Monitor de hotplug para Windows basado en polling.

    Windows no tiene un equivalente directo a udev sin registrar notificaciones
    de dispositivos mediante RegisterDeviceNotification (requiere un hilo de
    mensajes). Para mantener la implementación simple y sin dependencias GUI,
    se usa polling periódico como respaldo, que es lo que ya hace DeviceService.
    """

    def __init__(self, adapter: UsbAdapter) -> None:
        self._adapter = adapter
        self._error: str | None = None
        self._active = False

    @property
    def error(self) -> str | None:
        return self._error

    @property
    def active(self) -> bool:
        return self._active

    def start(self, on_event: Any) -> bool:
        """Inicia el modo polling (siempre disponible en Windows)."""
        del on_event  # El polling lo gestiona DeviceService; no hay callback udev.
        self._active = True
        self._error = None
        return True

    def stop(self) -> None:
        self._active = False
