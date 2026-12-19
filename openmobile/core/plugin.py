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


class VendorPlugin(ABC):
    """Contrato que debe cumplir cada plugin de fabricante.

    En la ETAPA 7 se amplía con detección de dispositivo, fuentes de firmware
    y operaciones de flashing propias de cada fabricante.
    """

    @property
    @abstractmethod
    def metadata(self) -> PluginMetadata:
        """Devuelve los metadatos públicos del plugin."""
