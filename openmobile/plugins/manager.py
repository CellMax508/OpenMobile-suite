"""Descubrimiento y registro de plugins de fabricante (incl. plugins de usuario)."""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import logging
import os
import pkgutil
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal

from openmobile.core.plugin import PluginMetadata, VendorPlugin

if TYPE_CHECKING:
    from openmobile.services.audit_service import AuditService

logger = logging.getLogger(__name__)

_INTERNAL_MODULES = frozenset({"manager", "base", "plugin_template"})

_USER_PLUGIN_NAMESPACE = "openmobile_user_plugins"

_VALID_PLUGIN_ID = re.compile(r"[a-z0-9][a-z0-9._-]*")

# Plantilla de plugin de usuario ejemplo (se copia al directorio de usuario).
PLUGIN_TEMPLATE = '''\
"""Plugin de fabricante de ejemplo (aporte de usuario)."""

from __future__ import annotations

from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin


class ExampleVendorPlugin(VendorPlugin):
    """Ejemplo de plugin de fabricante aportado por el usuario.

    Reemplaza los metadatos y la lógica de detección según tu dispositivo.
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="example-vendor",
            display_name="Example Vendor",
            vendors=("ExampleCorp",),
            capabilities=("detect",),
            description="Plugin de ejemplo para dispositivos Example Vendor.",
        )

    def detect(self, properties: dict[str, str]) -> bool:
        manufacturer = str(properties.get("ro.product.manufacturer", "")).strip().lower()
        return manufacturer == "example"

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        return (
            FirmwareSource(
                label="Soporte oficial Example Vendor",
                url="https://example.com/support",
                notes="URL de consulta oficial; no se descarga nada automáticamente.",
            ),
        )

    @property
    def partition_info(self) -> dict[str, str]:
        return {
            "modo_fastboot": "Consultar la documentación del fabricante.",
        }

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return ("Este es un plugin de ejemplo. Instala solo plugins de confianza.",)


PLUGIN = ExampleVendorPlugin()
'''


@dataclass(frozen=True)
class _PluginEntry:
    """Registro interno de un plugin cargado con su origen y ruta."""

    plugin: VendorPlugin
    origin: str  # "built-in" o "user"
    path: str | None  # ruta del archivo/directorio, None para built-in


@dataclass(frozen=True)
class PluginInfo:
    """Información pública de un plugin cargado (para la UI)."""

    plugin_id: str
    display_name: str
    origin: str  # "built-in" o "user"
    path: str | None


class PluginManager(QObject):
    """Carga plugins desde el paquete ``openmobile.plugins`` y desde un
    directorio de usuario aportado por el usuario.

    Cada módulo/paquete debe exponer un atributo ``PLUGIN`` con una instancia
    de :class:`VendorPlugin`. Los plugins que fallan se registran en
    ``errors`` y nunca interrumpen el arranque.

    Parameters
    ----------
    package:
        Paquete Python de plugins internos (por defecto ``openmobile.plugins``).
    user_dir:
        Directorio de plugins de usuario. Por defecto se usa
        ``$OPENMOBILE_PLUGINS_DIR`` o
        ``${XDG_DATA_HOME:-~/.local/share}/openmobile-suite/plugins``.
    audit:
        :class:`AuditService` opcional para registrar operaciones de install /
        remove / reload.
    """

    plugins_changed = Signal()

    def __init__(
        self,
        package: str = "openmobile.plugins",
        user_dir: str | Path | None = None,
        audit: AuditService | None = None,
    ) -> None:
        super().__init__()
        self._package = package
        self._audit = audit
        self._plugins: dict[str, _PluginEntry] = {}
        self._errors: list[str] = []

        if user_dir is None:
            user_dir = os.environ.get("OPENMOBILE_PLUGINS_DIR")
            if user_dir is None:
                xdg = os.environ.get("XDG_DATA_HOME")
                base = Path(xdg) if xdg else Path.home() / ".local" / "share"
                user_dir = base / "openmobile-suite" / "plugins"
        self._user_dir = Path(user_dir)

    # ------------------------------------------------------------------
    # Propiedades públicas
    # ------------------------------------------------------------------

    @property
    def plugins(self) -> tuple[VendorPlugin, ...]:
        """Plugins cargados, en orden de descubrimiento."""
        return tuple(entry.plugin for entry in self._plugins.values())

    @property
    def metadata(self) -> tuple[PluginMetadata, ...]:
        """Metadatos de los plugins cargados."""
        return tuple(entry.plugin.metadata for entry in self._plugins.values())

    @property
    def errors(self) -> tuple[str, ...]:
        """Errores de descubrimiento/carga."""
        return tuple(self._errors)

    @property
    def user_dir(self) -> Path:
        """Directorio de plugins de usuario."""
        return self._user_dir

    def plugin_details(self) -> tuple[PluginInfo, ...]:
        """Detalle de cada plugin con origen y ruta (para la UI)."""
        result: list[PluginInfo] = []
        for entry in self._plugins.values():
            metadata = entry.plugin.metadata
            result.append(
                PluginInfo(
                    plugin_id=metadata.plugin_id,
                    display_name=metadata.display_name,
                    origin=entry.origin,
                    path=entry.path,
                )
            )
        return tuple(result)

    def user_plugins(self) -> tuple[VendorPlugin, ...]:
        """Plugins aportados por el usuario (origen "user")."""
        return tuple(
            entry.plugin for entry in self._plugins.values() if entry.origin == "user"
        )

    def builtin_plugins(self) -> tuple[VendorPlugin, ...]:
        """Plugins internos (origen "built-in")."""
        return tuple(
            entry.plugin for entry in self._plugins.values() if entry.origin == "built-in"
        )

    # ------------------------------------------------------------------
    # Descubrimiento
    # ------------------------------------------------------------------

    def discover(self, *, force: bool = False) -> tuple[PluginMetadata, ...]:
        """Reinicia el registro e importa todos los plugins (internos + usuario).

        Siempre vuelve a descubrir desde cero; ``force`` se acepta por compatibilidad
        con la API pública.
        """
        del force  # discover siempre recarga desde cero
        self._plugins.clear()
        self._errors.clear()

        # 1. Plugins internos (paquete).
        try:
            package = importlib.import_module(self._package)
        except ImportError as exc:
            message = f"No se pudo importar el paquete de plugins {self._package!r}: {exc}"
            logger.warning(message)
            self._errors.append(message)
        else:
            package_paths = list(getattr(package, "__path__", ()))
            for module_info in pkgutil.iter_modules(package_paths):
                name = str(module_info.name)
                if name.startswith("_") or name in _INTERNAL_MODULES:
                    continue
                full_name = f"{self._package}.{name}"
                try:
                    module = importlib.import_module(full_name)
                except Exception as exc:  # un plugin roto no debe tumbar la app
                    message = f"Error al importar {full_name}: {exc}"
                    logger.warning(message)
                    self._errors.append(message)
                    continue
                self._register_from_module(module, full_name, origin="built-in")

        # 2. Plugins de usuario (directorio).
        self._discover_user_plugins()

        self.plugins_changed.emit()
        return self.metadata

    def reload(self) -> tuple[PluginMetadata, ...]:
        """Recarga todos los plugins (equivale a ``discover(force=True)``)."""
        return self.discover()

    # ------------------------------------------------------------------
    # Plugins internos (paquete)
    # ------------------------------------------------------------------

    def _register_from_module(
        self,
        module: ModuleType,
        full_name: str,
        *,
        origin: str = "built-in",
        path: str | None = None,
    ) -> None:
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

        # Validar metadatos antes de registrar.
        if not self._validate_metadata(candidate, full_name):
            return

        plugin_id = candidate.metadata.plugin_id

        # Duplicado: el registro existente gana (prioridad: built-in > user).
        if plugin_id in self._plugins:
            existing = self._plugins[plugin_id]
            message = (
                f"Plugin duplicado {plugin_id!r} ({full_name}); "
                f"se ignora (ya existe de {existing.origin})"
            )
            logger.warning(message)
            self._errors.append(message)
            return

        self._plugins[plugin_id] = _PluginEntry(candidate, origin, path)
        logger.info(
            "Plugin cargado: %s (%s)", plugin_id, candidate.metadata.display_name
        )

    def _validate_metadata(self, plugin: VendorPlugin, source: str) -> bool:
        """Valida los metadatos de un plugin. Devuelve True si es válido."""
        metadata = plugin.metadata

        plugin_id = metadata.plugin_id
        if not plugin_id or not _VALID_PLUGIN_ID.fullmatch(plugin_id):
            message = f"plugin_id inválido en {source}: {plugin_id!r}"
            logger.warning(message)
            self._errors.append(message)
            return False

        if not metadata.display_name:
            message = f"display_name vacío en {source}"
            logger.warning(message)
            self._errors.append(message)
            return False

        if not metadata.vendors:
            message = f"vendors vacío en {source}"
            logger.warning(message)
            self._errors.append(message)
            return False

        return True

    # ------------------------------------------------------------------
    # Plugins de usuario (directorio)
    # ------------------------------------------------------------------

    def _discover_user_plugins(self) -> None:
        """Carga plugins desde el directorio de usuario."""
        if not self._user_dir.exists():
            return

        for entry in sorted(self._user_dir.iterdir()):
            if entry.name.startswith("_"):
                continue
            if entry.is_file() and entry.suffix == ".py":
                self._load_user_plugin_file(entry)
            elif entry.is_dir() and (entry / "__init__.py").exists():
                self._load_user_plugin_package(entry)

    @staticmethod
    def _user_plugin_namespace(path: Path) -> str:
        """Namespace único para un plugin de usuario basado en su ruta."""
        digest = hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:16]
        return f"{_USER_PLUGIN_NAMESPACE}.{digest}"

    def _load_user_plugin_file(self, path: Path) -> None:
        namespace = self._user_plugin_namespace(path)
        try:
            spec = importlib.util.spec_from_file_location(namespace, path)
            if spec is None or spec.loader is None:
                message = f"No se pudo crear espec para {path}"
                logger.warning(message)
                self._errors.append(message)
                return
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception as exc:  # isolar fallos
            message = f"Error al importar plugin de usuario {path}: {exc}"
            logger.warning(message)
            self._errors.append(message)
            return
        self._register_from_module(module, str(path), origin="user", path=str(path))

    def _load_user_plugin_package(self, path: Path) -> None:
        init_file = path / "__init__.py"
        namespace = self._user_plugin_namespace(path)
        try:
            spec = importlib.util.spec_from_file_location(namespace, init_file)
            if spec is None or spec.loader is None:
                message = f"No se pudo crear espec para {init_file}"
                logger.warning(message)
                self._errors.append(message)
                return
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception as exc:  # isolar fallos
            message = f"Error al importar plugin de usuario {path}: {exc}"
            logger.warning(message)
            self._errors.append(message)
            return
        self._register_from_module(module, str(path), origin="user", path=str(path))

    # ------------------------------------------------------------------
    # Instalación / eliminación / recarga de plugins de usuario
    # ------------------------------------------------------------------

    def install(self, path: str | Path) -> None:
        """Instala un plugin de usuario desde un archivo .py o paquete.

        Valida el plugin antes de copiarlo, protege contra path traversal,
        copia al directorio de usuario y recarga. Nunca sobrescribe un plugin
        interno ni un plugin de usuario con el mismo plugin_id.
        """
        source = Path(path)
        if not source.exists():
            message = f"El archivo no existe: {source}"
            logger.warning(message)
            self._errors.append(message)
            self._audit_log(
                "plugin.install",
                "error",
                target=str(source),
                details="archivo no encontrado",
            )
            return

        if source.is_file() and source.suffix == ".py":
            plugin = self._load_and_validate_file(source)
        elif source.is_dir() and (source / "__init__.py").exists():
            plugin = self._load_and_validate_package(source)
        else:
            message = f"No es un archivo .py ni un paquete de plugin válido: {source}"
            logger.warning(message)
            self._errors.append(message)
            self._audit_log(
                "plugin.install",
                "error",
                target=str(source),
                details="no es un plugin válido",
            )
            return

        if plugin is None:
            message = f"Plugin inválido, no se instala: {source}"
            logger.warning(message)
            self._errors.append(message)
            self._audit_log(
                "plugin.install",
                "error",
                target=str(source),
                details="plugin inválido",
            )
            return

        plugin_id = plugin.metadata.plugin_id

        # Rechazar duplicados antes de copiar.
        if plugin_id in self._plugins:
            message = f"Plugin duplicado {plugin_id!r}; no se instala"
            logger.warning(message)
            self._errors.append(message)
            self._audit_log("plugin.install", "error", target=plugin_id, details="duplicado")
            return

        # Copiar al directorio de usuario (basename solo, sin path traversal).
        try:
            self._user_dir.mkdir(parents=True, exist_ok=True)
            dest = self._user_dir / source.name
            if source.is_dir():
                shutil.copytree(source, dest, dirs_exist_ok=False)
            else:
                shutil.copy2(source, dest)
        except OSError as exc:
            message = f"No se pudo copiar {source} a {self._user_dir}: {exc}"
            logger.warning(message)
            self._errors.append(message)
            self._audit_log("plugin.install", "error", target=str(source), details=str(exc))
            return

        # Recargar para registrar el nuevo plugin.
        self.reload()
        self._audit_log(
            "plugin.install",
            "ok",
            target=plugin_id,
            details=f"copiado a {dest}",
        )
        logger.info("Plugin de usuario instalado: %s (%s)", plugin_id, dest)

    def _load_and_validate_file(self, path: Path) -> VendorPlugin | None:
        """Importa y valida un archivo .py sin registrarlo."""
        namespace = self._user_plugin_namespace(path)
        try:
            spec = importlib.util.spec_from_file_location(namespace, path)
            if spec is None or spec.loader is None:
                return None
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception:
            return None
        return self._validate_candidate(module, str(path))

    def _load_and_validate_package(self, path: Path) -> VendorPlugin | None:
        """Importa y valida un paquete (__init__.py) sin registrarlo."""
        init_file = path / "__init__.py"
        namespace = self._user_plugin_namespace(path)
        try:
            spec = importlib.util.spec_from_file_location(namespace, init_file)
            if spec is None or spec.loader is None:
                return None
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception:
            return None
        return self._validate_candidate(module, str(path))

    @staticmethod
    def _validate_candidate(module: ModuleType, source: str) -> VendorPlugin | None:
        candidate = getattr(module, "PLUGIN", None)
        if candidate is None or not isinstance(candidate, VendorPlugin):
            return None
        metadata = candidate.metadata
        plugin_id = metadata.plugin_id
        if not plugin_id or not _VALID_PLUGIN_ID.fullmatch(plugin_id):
            return None
        if not metadata.display_name:
            return None
        if not metadata.vendors:
            return None
        return candidate

    def remove(self, plugin_id: str) -> None:
        """Elimina un plugin de usuario (nunca internos).

        Elimina el archivo del disco y recarga. Nunca elimina plugins built-in.
        """
        entry = self._plugins.get(plugin_id)
        if entry is None:
            message = f"Plugin no encontrado: {plugin_id}"
            logger.warning(message)
            self._errors.append(message)
            self._audit_log("plugin.remove", "error", target=plugin_id, details="no encontrado")
            return

        if entry.origin != "user":
            message = f"No se puede eliminar plugin interno: {plugin_id}"
            logger.warning(message)
            self._errors.append(message)
            self._audit_log(
                "plugin.remove",
                "error",
                target=plugin_id,
                details="plugin interno, no se puede eliminar",
            )
            return

        # Eliminar archivo/directorio del disco.
        if entry.path:
            try:
                plugin_path = Path(entry.path)
                if plugin_path.is_dir():
                    shutil.rmtree(plugin_path)
                elif plugin_path.exists():
                    plugin_path.unlink()
            except OSError as exc:
                logger.warning("No se pudo eliminar archivo de plugin %s: %s", entry.path, exc)

        del self._plugins[plugin_id]
        self.reload()
        self._audit_log("plugin.remove", "ok", target=plugin_id, details="plugin de usuario eliminado")
        logger.info("Plugin de usuario eliminado: %s", plugin_id)

    def create_example_template(self, target_path: str | Path) -> None:
        """Escribe la plantilla de ejemplo en ``target_path``."""
        target = Path(target_path)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(PLUGIN_TEMPLATE, encoding="utf-8")
        except OSError as exc:
            message = f"No se pudo escribir la plantilla en {target}: {exc}"
            logger.warning(message)
            self._errors.append(message)
            raise

    # ------------------------------------------------------------------
    # Auditoría
    # ------------------------------------------------------------------

    def _audit_log(
        self,
        action: str,
        result: str,
        *,
        target: str | None = None,
        details: str | None = None,
    ) -> None:
        if self._audit is not None:
            try:
                self._audit.log(action, result, target=target, details=details)
            except Exception:  # la auditoría nunca debe romper el flujo
                logger.warning("No se pudo registrar auditoría para %s", action)
