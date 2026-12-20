"""Servicio de la pantalla de Inicio: snapshot real del estado de la app."""

from __future__ import annotations

from dataclasses import dataclass

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.audit import AuditEntry
from openmobile.core.device import DetectedDevice, DeviceSnapshot, ToolStatus
from openmobile.core.plugin import PluginMetadata
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
from openmobile.services.audit_service import AuditService
from openmobile.services.device_service import DeviceService


@dataclass(frozen=True)
class HomeSnapshot:
    """Datos reales disponibles para la pantalla de Inicio."""

    device_connected: bool
    manufacturer: str | None
    model: str | None
    connection_status: str
    devices: tuple[DetectedDevice, ...]
    tools: tuple[ToolStatus, ...]
    serial_authorized: bool
    plugins: tuple[PluginMetadata, ...]
    operations: tuple[AuditEntry, ...]
    storage_limited: bool


class HomeService:
    """Compone el estado de Inicio a partir de detección, auditoría y plugins.

    Si se le pasa un ``DeviceService``, el snapshot incorpora el estado real de
    detección; si no (por ejemplo en tests antiguos), se muestra el estado
    vacío honesto sin datos simulados.
    """

    def __init__(
        self,
        audit: AuditService,
        plugins: PluginManager,
        storage: StorageManager,
        device_service: DeviceService | None = None,
    ) -> None:
        self._audit = audit
        self._plugins = plugins
        self._storage = storage
        self._device_service = device_service

    @property
    def audit(self) -> AuditService:
        """Servicio de auditoría (acceso público, sin atributos privados)."""
        return self._audit

    @property
    def db(self) -> SQLiteAdapter:
        """Adaptador de base de datos subyacente (acceso público, sin atributos privados)."""
        return self._audit.db

    @property
    def device_service(self) -> DeviceService | None:
        """Servicio de detección subyacente, para suscribirse a sus señales."""
        return self._device_service

    def snapshot(self, *, operations_limit: int = 10) -> HomeSnapshot:
        """Devuelve un snapshot con los datos reales disponibles."""
        devices: tuple[DetectedDevice, ...] = ()
        tools: tuple[ToolStatus, ...] = ()
        serial_authorized = False
        if self._device_service is not None:
            snapshot: DeviceSnapshot = self._device_service.snapshot
            devices = snapshot.devices
            tools = snapshot.tools
            serial_authorized = snapshot.serial_authorized

        connected = bool(devices)
        manufacturer: str | None = None
        model: str | None = None
        if devices:
            manufacturer = devices[0].manufacturer
            model = devices[0].model

        return HomeSnapshot(
            device_connected=connected,
            manufacturer=manufacturer,
            model=model,
            connection_status="connected" if connected else "disconnected",
            devices=devices,
            tools=tools,
            serial_authorized=serial_authorized,
            plugins=self._plugins.metadata,
            operations=self._audit.recent(operations_limit),
            storage_limited=self._storage.limited_mode,
        )
