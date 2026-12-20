"""Interfaz común para el backend USB multiplataforma.

Define el contrato que debe cumplir cualquier adaptador de enumeración USB
(Linux con pyudev, Windows con SetupAPI/CfgMgr32 vía ctypes) para que
``DeviceService`` no dependa de una implementación concreta ni importe
``pyudev`` en Windows.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, runtime_checkable

from openmobile.core.device import UsbListing


@runtime_checkable
class UsbAdapter(Protocol):
    """Enumeración de dispositivos USB (sin importar pyudev en Windows)."""

    @property
    def error(self) -> str | None:
        """Motivo por el que el adaptador no está disponible, si corresponde."""

    def list_devices(self, *, include_serial: bool = False) -> UsbListing:
        """Devuelve dispositivos USB de tipo ``usb_device``.

        El serial USB solo se lee cuando ``include_serial`` es True, es decir,
        con autorización explícita del usuario.
        """


@runtime_checkable
class UsbHotplugMonitor(Protocol):
    """Monitor de eventos USB (hotplug); polling es el respaldo."""

    @property
    def error(self) -> str | None:
        """Motivo por el que el monitor no está activo, si corresponde."""

    @property
    def active(self) -> bool:
        """True si el monitor está en ejecución."""

    def start(self, on_event: Callable[[], None]) -> bool:
        """Inicia el monitor y devuelve True si tuvo éxito."""

    def stop(self) -> None:
        """Detiene el monitor si estaba activo."""
