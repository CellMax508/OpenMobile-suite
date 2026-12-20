"""Modelos de dominio para detección de dispositivos Android."""

from __future__ import annotations

from dataclasses import dataclass, field

TRANSPORT_ADB = "adb"
TRANSPORT_FASTBOOT = "fastboot"
TRANSPORT_USB = "usb"


@dataclass(frozen=True)
class AdbDevice:
    """Entrada cruda de ``adb devices -l``."""

    serial: str
    state: str
    attributes: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class AdbListing:
    """Resultado de consultar ``adb devices -l``."""

    devices: tuple[AdbDevice, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class FastbootDevice:
    """Entrada cruda de ``fastboot devices``."""

    serial: str
    state: str = "fastboot"


@dataclass(frozen=True)
class FastbootListing:
    """Resultado de consultar ``fastboot devices``."""

    devices: tuple[FastbootDevice, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class UsbDeviceInfo:
    """Dispositivo USB enumerado por pyudev."""

    vendor_id: str
    product_id: str
    bus: str | None = None
    device_number: str | None = None
    manufacturer: str | None = None
    product: str | None = None
    serial: str | None = None


@dataclass(frozen=True)
class UsbListing:
    """Resultado de enumerar dispositivos USB."""

    devices: tuple[UsbDeviceInfo, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class DetectedDevice:
    """Dispositivo detectado y combinado, listo para UI e historial.

    ``serial`` solo contiene un valor si el usuario autorizó mostrar y
    registrar el número de serie. En caso contrario es ``None``.
    """

    transport: str
    state: str
    serial: str | None = None
    vendor_id: str | None = None
    product_id: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    product: str | None = None
    device: str | None = None
    android_version: str | None = None
    sdk: str | None = None
    brand: str | None = None  # ro.product.brand (puede diferir de manufacturer)

    @property
    def label(self) -> str:
        """Nombre legible sin exponer el serial."""
        if self.model:
            return self.model
        if self.manufacturer:
            return self.manufacturer
        if self.product:
            return self.product
        return f"{self.transport} ({self.state})"


@dataclass(frozen=True)
class ToolStatus:
    """Estado de disponibilidad de una herramienta de detección."""

    name: str
    available: bool
    detail: str


@dataclass(frozen=True)
class DeviceSnapshot:
    """Estado completo de la detección para la UI."""

    devices: tuple[DetectedDevice, ...] = ()
    tools: tuple[ToolStatus, ...] = ()
    serial_authorized: bool = False


@dataclass(frozen=True)
class DeviceHistoryEntry:
    """Fila del historial de conexiones."""

    id: int
    connected_at: str
    disconnected_at: str | None
    transport: str
    state: str
    serial: str | None
    vendor_id: str | None
    product_id: str | None
    manufacturer: str | None
    model: str | None
    product: str | None
    device: str | None
    android_version: str | None
    sdk: str | None
