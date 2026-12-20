"""Adaptadores USB multiplataforma.

Linux: pyudev (en ``openmobile/adapters/usb_adapter.py``).
Windows: SetupAPI/CfgMgr32 vía ctypes (en ``openmobile/adapters/usb_windows.py``).

``create_usb_adapter()`` y ``create_usb_hotplug()`` devuelven la implementación
correcta para la plataforma actual sin importar nunca ``pyudev`` en Windows.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from openmobile.core.device import UsbDeviceInfo, UsbListing
from openmobile.core.platform_support import is_windows
from openmobile.core.vendors import normalize_vendor_id


class UsbAdapter:
    """Enumera dispositivos USB mediante pyudev (solo Linux).

    Tolerante a fallos: si pyudev o udev no están disponibles, devuelve un
    error controlado en vez de tumbar la aplicación.
    """

    def __init__(self, context: Any | None = None) -> None:
        self._context: Any = context
        self._error: str | None = None
        if context is None:
            try:
                import pyudev

                self._context = pyudev.Context()
            except Exception as exc:
                self._error = f"USB (pyudev) no disponible: {exc}"

    @property
    def context(self) -> Any | None:
        """Contexto pyudev subyacente (útil para el monitor)."""
        return self._context

    @property
    def error(self) -> str | None:
        """Motivo por el que el adaptador no está disponible, si corresponde."""
        return self._error

    def list_devices(self, *, include_serial: bool = False) -> UsbListing:
        """Devuelve dispositivos USB de tipo ``usb_device``.

        El serial USB solo se lee cuando ``include_serial`` es True, es decir,
        con autorización explícita del usuario.
        """
        if self._context is None:
            return UsbListing(error=self._error or "USB (pyudev) no disponible")
        try:
            devices: list[UsbDeviceInfo] = []
            for device in self._context.list_devices(subsystem="usb"):
                if device.get("DEVTYPE") != "usb_device":
                    continue
                properties = device.properties
                raw_vendor = device.get("ID_VENDOR_ID") or properties.get("ID_VENDOR_ID")
                raw_product = device.get("ID_MODEL_ID") or properties.get("ID_MODEL_ID")
                if not raw_vendor or not raw_product:
                    continue
                serial = properties.get("ID_SERIAL_SHORT") if include_serial else None
                manufacturer = device.get("ID_VENDOR_FROM_DATABASE") or device.get("ID_VENDOR")
                product = device.get("ID_MODEL_FROM_DATABASE") or device.get("ID_MODEL")
                bus = properties.get("BUSNUM")
                devnum = properties.get("DEVNUM")
                devices.append(
                    UsbDeviceInfo(
                        vendor_id=normalize_vendor_id(str(raw_vendor)) or str(raw_vendor),
                        product_id=str(raw_product).lower(),
                        bus=str(bus) if bus else None,
                        device_number=str(devnum) if devnum else None,
                        manufacturer=str(manufacturer) if manufacturer else None,
                        product=str(product) if product else None,
                        serial=str(serial) if serial else None,
                    )
                )
            return UsbListing(devices=tuple(devices))
        except Exception as exc:
            return UsbListing(error=f"Error al enumerar USB: {exc}")


class UsbHotplugMonitor:
    """Monitor udev de eventos USB; ejecuta un callback ante add/remove.

    Si el monitor no puede iniciarse, la aplicación sigue funcionando con el
    polling periódico del servicio de dispositivos.
    """

    def __init__(self, adapter: UsbAdapter) -> None:
        self._adapter = adapter
        self._observer: Any | None = None
        self._error: str | None = None

    @property
    def error(self) -> str | None:
        """Motivo por el que el monitor no está activo, si corresponde."""
        return self._error

    @property
    def active(self) -> bool:
        """True si el monitor udev está en ejecución."""
        return self._observer is not None

    def start(self, on_event: Callable[[], None]) -> bool:
        """Inicia el monitor en un hilo daemon y devuelve True si tuvo éxito."""
        if self._observer is not None:
            return True
        context = self._adapter.context
        if context is None:
            self._error = "USB (pyudev) no disponible para monitoreo"
            return False
        try:
            import pyudev

            monitor = pyudev.Monitor.from_netlink(context)
            monitor.filter_by(subsystem="usb", device_type="usb_device")
            observer = pyudev.MonitorObserver(
                monitor, callback=lambda action, device: on_event()
            )
            observer.daemon = True
            observer.start()
            self._observer = observer
            self._error = None
            return True
        except Exception as exc:
            self._error = f"Monitor udev no disponible: {exc}"
            return False

    def stop(self) -> None:
        """Detiene el monitor si estaba activo."""
        observer = self._observer
        self._observer = None
        if observer is None:
            return
        try:
            observer.stop()
        except Exception:
            # El hilo daemon no debe bloquear el cierre de la aplicación.
            pass


# ---------------------------------------------------------------------------
# Factory multiplataforma
# ---------------------------------------------------------------------------

def create_usb_adapter() -> Any:
    """Devuelve el adaptador USB de la plataforma actual.

    En Linux se usa pyudev. En Windows se usa SetupAPI/CfgMgr32 vía ctypes
    y nunca se importa ``pyudev``.
    """
    if is_windows():
        from openmobile.adapters.usb_windows import WindowsUsbAdapter

        return WindowsUsbAdapter()
    return UsbAdapter()


def create_usb_hotplug(adapter: Any) -> Any:
    """Devuelve el monitor de hotplug de la plataforma actual.

    En Linux se usa udev. En Windows se usa polling (sin notificaciones de
    dispositivo nativas sin un hilo de mensajes).
    """
    if is_windows():
        from openmobile.adapters.usb_windows import WindowsUsbHotplugMonitor

        return WindowsUsbHotplugMonitor(adapter)
    return UsbHotplugMonitor(adapter)
