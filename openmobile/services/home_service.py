"""Servicio de la pantalla de Inicio: snapshot real del estado de la app."""

from __future__ import annotations

from dataclasses import dataclass

from openmobile.core.audit import AuditEntry
from openmobile.core.plugin import PluginMetadata
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
from openmobile.services.audit_service import AuditService


@dataclass(frozen=True)
class HomeSnapshot:
    """Datos reales disponibles para la pantalla de Inicio.

    En la ETAPA 2 todavía no existe detección de dispositivos: los campos del
    dispositivo quedan vacíos y la UI muestra el estado vacío correspondiente.
    """

    device_connected: bool
    manufacturer: str | None
    model: str | None
    connection_status: str
    plugins: tuple[PluginMetadata, ...]
    operations: tuple[AuditEntry, ...]
    storage_limited: bool


class HomeService:
    """Compone el estado de Inicio a partir de auditoría, plugins y storage."""

    def __init__(
        self,
        audit: AuditService,
        plugins: PluginManager,
        storage: StorageManager,
    ) -> None:
        self._audit = audit
        self._plugins = plugins
        self._storage = storage

    def snapshot(self, *, operations_limit: int = 10) -> HomeSnapshot:
        """Devuelve un snapshot con los datos reales disponibles."""
        return HomeSnapshot(
            device_connected=False,
            manufacturer=None,
            model=None,
            connection_status="disconnected",
            plugins=self._plugins.metadata,
            operations=self._audit.recent(operations_limit),
            storage_limited=self._storage.limited_mode,
        )
