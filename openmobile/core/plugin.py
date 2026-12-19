"""Interfaz de plugins de fabricante (VendorPlugin)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class PluginMetadata:
    """Metadatos públicos de un plugin de fabricante."""

    plugin_id: str
    display_name: str
    vendors: tuple[str, ...]
    capabilities: tuple[str, ...] = ()
    description: str = ""


@dataclass(frozen=True)
class FirmwareSource:
    """Fuente de firmware oficial de referencia (sin descargas automáticas).

    ``url`` es solo una URL de consulta; el plugin nunca descarga nada por sí
    mismo. Los checksums no se inventan ni se almacenan aquí.
    """

    label: str
    url: str
    notes: str = ""


class VendorPlugin(ABC):
    """Contrato que debe cumplir cada plugin de fabricante.

    Ampliada en la ETAPA 7 con detección de dispositivo (a partir de
    propiedades getprop, sin ejecutar hardware), fuentes de firmware
    oficiales (URLs de referencia, sin descargas automáticas), información
    de particiones/modo fastboot y notas/avisos del fabricante.
    """

    @property
    @abstractmethod
    def metadata(self) -> PluginMetadata:
        """Devuelve los metadatos públicos del plugin."""

    def detect(self, properties: dict[str, str]) -> bool:
        """Indica si el plugin aplica a un dispositivo.

        ``properties`` es un diccionario de propiedades tipo ``getprop``
        (clave -> valor). No se ejecuta ningún comando de hardware; solo se
        inspecciona el diccionario recibido.
        """
        del properties  # por defecto no se detecta nada
        return False

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        """Fuentes oficiales de firmware del fabricante (solo URLs de consulta)."""
        return ()

    @property
    def partition_info(self) -> dict[str, str]:
        """Información de particiones y modo fastboot del fabricante."""
        return {}

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        """Notas y avisos del fabricante para el usuario."""
        return ()
