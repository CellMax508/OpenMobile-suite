"""Descubrimiento y registro de plugins de fabricante."""

from __future__ import annotations

import importlib
import logging
import pkgutil
from types import ModuleType

from openmobile.core.plugin import PluginMetadata, VendorPlugin

logger = logging.getLogger(__name__)

_INTERNAL_MODULES = frozenset({"manager", "base"})


class PluginManager:
    """Carga plugins desde un paquete Python.

    Cada módulo del paquete que no sea interno debe exponer un atributo
    ``PLUGIN`` con una instancia de :class:`VendorPlugin`. Un plugin que falla
    al importarse se registra en ``errors`` y no interrumpe el arranque.
    """

    def __init__(self, package: str = "openmobile.plugins") -> None:
        self._package = package
        self._plugins: dict[str, VendorPlugin] = {}
        self._errors: list[str] = []

    @property
    def plugins(self) -> tuple[VendorPlugin, ...]:
        """Plugins cargados, en orden de descubrimiento."""
        return tuple(self._plugins.values())

    @property
    def metadata(self) -> tuple[PluginMetadata, ...]:
        """Metadatos de los plugins cargados."""
        return tuple(plugin.metadata for plugin in self._plugins.values())

    @property
    def errors(self) -> tuple[str, ...]:
        """Errores de descubrimiento/carga."""
        return tuple(self._errors)

    def discover(self) -> tuple[PluginMetadata, ...]:
        """Reinicia el registro e importa todos los plugins del paquete."""
        self._plugins.clear()
        self._errors.clear()

        try:
            package = importlib.import_module(self._package)
        except ImportError as exc:
            message = f"No se pudo importar el paquete de plugins {self._package!r}: {exc}"
            logger.warning(message)
            self._errors.append(message)
            return self.metadata

        package_paths = list(getattr(package, "__path__", ()))
        for module_info in pkgutil.iter_modules(package_paths):
            name = str(module_info.name)
            if name.startswith("_") or name in _INTERNAL_MODULES:
                continue
            full_name = f"{self._package}.{name}"
            try:
                module = importlib.import_module(full_name)
            except Exception as exc:  # un plugin roto no debe tumbar la aplicación
                message = f"Error al importar {full_name}: {exc}"
                logger.warning(message)
                self._errors.append(message)
                continue
            self._register_from_module(module, full_name)

        return self.metadata

    def register(self, plugin: VendorPlugin, *, source: str = "manual") -> None:
        """Registra un plugin; ignora identificadores duplicados."""
        plugin_id = plugin.metadata.plugin_id
        if plugin_id in self._plugins:
            message = f"Plugin duplicado {plugin_id!r} ({source}); se ignora"
            logger.warning(message)
            self._errors.append(message)
            return
        self._plugins[plugin_id] = plugin
        logger.info("Plugin cargado: %s (%s)", plugin_id, plugin.metadata.display_name)

    def _register_from_module(self, module: ModuleType, full_name: str) -> None:
        candidate = getattr(module, "PLUGIN", None)
        if candidate is None:
            message = f"{full_name} no exporta PLUGIN; se ignora"
            logger.warning(message)
            self._errors.append(message)
            return
        if not isinstance(candidate, VendorPlugin):
            message = f"{full_name}.PLUGIN no es una instancia de VendorPlugin"
            logger.warning(message)
            self._errors.append(message)
            return
        self.register(candidate, source=full_name)
