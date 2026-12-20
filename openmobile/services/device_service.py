"""Servicio de detección de dispositivos USB/ADB/Fastboot con hotplug."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone

from PySide6.QtCore import QObject, QTimer, Signal

from openmobile.adapters.adb_adapter import AdbAdapter
from openmobile.adapters.device_repository import DeviceRepository
from openmobile.adapters.fastboot_adapter import FastbootAdapter
from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.adapters.usb_adapter import (
    UsbAdapter,
    UsbHotplugMonitor,
    create_usb_adapter,
    create_usb_hotplug,
)
from openmobile.core.device import (
    TRANSPORT_ADB,
    TRANSPORT_FASTBOOT,
    TRANSPORT_USB,
    AdbListing,
    DetectedDevice,
    DeviceHistoryEntry,
    DeviceSnapshot,
    FastbootListing,
    ToolStatus,
    UsbListing,
)
from openmobile.core.vendors import is_android_vendor, vendor_for_id
from openmobile.services.audit_service import AuditService
from openmobile.services.config_service import ConfigService

logger = logging.getLogger(__name__)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class _Session:
    row_id: int
    last_device: DetectedDevice


class DeviceService(QObject):
    """Detecta dispositivos, mantiene el historial y emite cambios por señal Qt.

    Combina enumeración USB con pyudev, polling de ``adb devices -l`` y
    ``fastboot devices``, identificación con ``getprop``/VID-PID y un monitor
    udev opcional para hotplug inmediato (con polling como respaldo).
    """

    devices_changed = Signal(object)
    _hotplug_received = Signal()

    def __init__(
        self,
        db: SQLiteAdapter,
        audit: AuditService,
        config: ConfigService,
        *,
        adb: AdbAdapter | None = None,
        fastboot: FastbootAdapter | None = None,
        usb: UsbAdapter | None = None,
        hotplug: UsbHotplugMonitor | None = None,
        poll_interval_ms: int = 2000,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._db = db
        self._audit = audit
        self._config = config
        self._adb = adb or AdbAdapter()
        self._fastboot = fastboot or FastbootAdapter()
        self._usb = usb or create_usb_adapter()
        self._hotplug = hotplug or create_usb_hotplug(self._usb)
        self._repo = DeviceRepository(db)
        self._poll_interval_ms = poll_interval_ms

        self._timer = QTimer(self)
        self._timer.setInterval(poll_interval_ms)
        self._timer.timeout.connect(self.scan)
        self._hotplug_received.connect(self._on_hotplug)

        self._sessions: dict[str, _Session] = {}
        self._snapshot = DeviceSnapshot(serial_authorized=config.serial_authorized())
        self._started = False
        self._scanning = False

    # ------------------------------------------------------------------
    # Estado y ciclo de vida
    # ------------------------------------------------------------------

    @property
    def snapshot(self) -> DeviceSnapshot:
        """Último estado detectado."""
        return self._snapshot

    @property
    def serial_authorized(self) -> bool:
        """True si está autorizado mostrar/registrar el serial."""
        return self._config.serial_authorized()

    @property
    def poll_interval_ms(self) -> int:
        """Intervalo de polling configurado."""
        return self._poll_interval_ms

    @property
    def db(self) -> SQLiteAdapter:
        """Adaptador SQLite subyacente."""
        return self._db

    def start(self) -> None:
        """Inicia polling, monitor udev y realiza el primer escaneo."""
        if self._started:
            return
        self._started = True

        closed = self._repo.close_open_connections()
        if closed:
            logger.info(
                "Sesiones abiertas de una ejecución anterior cerradas: %d", closed
            )

        if self._hotplug.start(self._hotplug_received.emit):
            logger.info("Monitor USB udev activo")
        else:
            logger.warning(
                "%s; se continúa con polling periódico",
                self._hotplug.error or "Monitor USB udev no disponible",
            )

        snapshot = self.scan()
        self._timer.start()
        tool_summary = "; ".join(
            f"{tool.name}={'ok' if tool.available else 'no disponible'}"
            for tool in snapshot.tools
        )
        logger.info(
            "Detección inicial: %d dispositivo(s); %s",
            len(snapshot.devices),
            tool_summary,
        )

    def stop(self) -> None:
        """Detiene polling/monitor y cierra las sesiones activas."""
        if not self._started:
            self._hotplug.stop()
            return
        self._started = False
        self._timer.stop()
        self._hotplug.stop()
        now = _utc_now()
        for session in self._sessions.values():
            self._repo.close_connection(session.row_id, disconnected_at=now)
            self._audit.log(
                "device_disconnected",
                "ok",
                target=session.last_device.label,
                details=json.dumps(
                    {
                        "transport": session.last_device.transport,
                        "reason": "app_shutdown",
                    },
                    ensure_ascii=False,
                ),
            )
        self._sessions.clear()

    def _on_hotplug(self) -> None:
        if self._started:
            self.scan()

    # ------------------------------------------------------------------
    # Autorización de serial
    # ------------------------------------------------------------------

    def set_serial_authorized(self, authorized: bool) -> None:
        """Activa o revoca la autorización de serial y actualiza historial/UI."""
        if self._config.serial_authorized() == authorized:
            return
        self._config.set_serial_authorized(authorized)
        if not authorized:
            self._repo.clear_serials()
        self._audit.log(
            "serial_authorization",
            "ok",
            details="enabled" if authorized else "disabled",
        )
        self.scan(force_notify=True)

    # ------------------------------------------------------------------
    # Escaneo
    # ------------------------------------------------------------------

    def scan(self, *, force_notify: bool = False) -> DeviceSnapshot:
        """Ejecuta un escaneo completo y actualiza historial y snapshot."""
        if self._scanning:
            return self._snapshot
        self._scanning = True
        try:
            authorized = self._config.serial_authorized()
            adb_listing = self._adb.list_devices()
            fastboot_listing = self._fastboot.list_devices()
            usb_listing = self._usb.list_devices(include_serial=authorized)

            observed = self._build_devices(
                adb_listing,
                fastboot_listing,
                usb_listing,
                serial_authorized=authorized,
            )
            tools = self._build_tool_status(adb_listing, fastboot_listing, usb_listing)
            self._update_history(observed)

            snapshot = DeviceSnapshot(
                devices=tuple(device for _, device in observed),
                tools=tools,
                serial_authorized=authorized,
            )
            changed = force_notify or snapshot != self._snapshot
            self._snapshot = snapshot
            if changed:
                self.devices_changed.emit(snapshot)
            return snapshot
        finally:
            self._scanning = False

    def recent_connections(self, limit: int = 20) -> tuple[DeviceHistoryEntry, ...]:
        """Devuelve el historial reciente de conexiones."""
        return self._repo.recent_connections(limit)

    def _build_devices(
        self,
        adb_listing: AdbListing,
        fastboot_listing: FastbootListing,
        usb_listing: UsbListing,
        *,
        serial_authorized: bool,
    ) -> tuple[tuple[str, DetectedDevice], ...]:
        usb_devices = usb_listing.devices
        android_usb_indices = [
            index
            for index, usb_device in enumerate(usb_devices)
            if is_android_vendor(usb_device.vendor_id)
        ]
        # Dispositivos USB identificados pero no Android (p. ej. Apple VID 05ac).
        # Se muestran en el laboratorio con transport=TRANSPORT_USB aunque ADB/
        # fastboot no los reconozcan.
        apple_usb_indices = [
            index
            for index, usb_device in enumerate(usb_devices)
            if vendor_for_id(usb_device.vendor_id) is not None
            and not is_android_vendor(usb_device.vendor_id)
        ]
        used_usb: set[int] = set()
        serial_to_usb: dict[str, int] = {}
        if serial_authorized:
            for index in android_usb_indices:
                usb_serial = usb_devices[index].serial
                if usb_serial:
                    serial_to_usb.setdefault(usb_serial, index)

        polled_count = len(adb_listing.devices) + len(fastboot_listing.devices)

        def find_usb(serial: str) -> int | None:
            if serial_authorized:
                matched = serial_to_usb.get(serial)
                if matched is not None and matched not in used_usb:
                    return matched
            unused = [index for index in android_usb_indices if index not in used_usb]
            if polled_count == 1 and len(unused) == 1:
                return unused[0]
            return None

        observed: list[tuple[str, DetectedDevice]] = []
        seen_keys: set[str] = set()

        def add(key: str, device: DetectedDevice) -> None:
            unique_key = key
            suffix = 1
            while unique_key in seen_keys:
                suffix += 1
                unique_key = f"{key}#{suffix}"
            seen_keys.add(unique_key)
            observed.append((unique_key, device))

        for adb_device in adb_listing.devices:
            properties: dict[str, str] = {}
            if adb_device.state == "device":
                properties, prop_error = self._adb.getprop(adb_device.serial)
                if prop_error:
                    logger.debug(
                        "No se pudo leer getprop de un dispositivo ADB: %s", prop_error
                    )
            attributes = adb_device.attributes
            usb_index = find_usb(adb_device.serial)
            usb_info = usb_devices[usb_index] if usb_index is not None else None
            if usb_index is not None:
                used_usb.add(usb_index)

            vendor_id = usb_info.vendor_id if usb_info else None
            product_id = usb_info.product_id if usb_info else None
            manufacturer = (
                properties.get("ro.product.manufacturer")
                or (usb_info.manufacturer if usb_info else None)
                or vendor_for_id(vendor_id)
            )
            model = (
                properties.get("ro.product.model")
                or attributes.get("model")
                or (usb_info.product if usb_info else None)
            )
            product = (
                properties.get("ro.product.name")
                or attributes.get("product")
                or (usb_info.product if usb_info else None)
            )
            device_name = properties.get("ro.product.device") or attributes.get("device")
            add(
                f"adb:{adb_device.serial}",
                DetectedDevice(
                    transport=TRANSPORT_ADB,
                    state=adb_device.state,
                    serial=adb_device.serial if serial_authorized else None,
                    vendor_id=vendor_id,
                    product_id=product_id,
                    manufacturer=manufacturer,
                    model=model,
                    product=product,
                    device=device_name,
                    android_version=properties.get("ro.build.version.release"),
                    sdk=properties.get("ro.build.version.sdk"),
                    brand=properties.get("ro.product.brand"),
                ),
            )

        for fastboot_device in fastboot_listing.devices:
            usb_index = find_usb(fastboot_device.serial)
            usb_info = usb_devices[usb_index] if usb_index is not None else None
            if usb_index is not None:
                used_usb.add(usb_index)
            vendor_id = usb_info.vendor_id if usb_info else None
            product_id = usb_info.product_id if usb_info else None
            add(
                f"fastboot:{fastboot_device.serial}",
                DetectedDevice(
                    transport=TRANSPORT_FASTBOOT,
                    state=fastboot_device.state,
                    serial=fastboot_device.serial if serial_authorized else None,
                    vendor_id=vendor_id,
                    product_id=product_id,
                    manufacturer=(
                        usb_info.manufacturer if usb_info else None
                    )
                    or vendor_for_id(vendor_id),
                    model=usb_info.product if usb_info else None,
                    product=usb_info.product if usb_info else None,
                ),
            )

        # Dispositivos USB Android conocidos.
        for index in android_usb_indices:
            if index in used_usb:
                continue
            usb_info = usb_devices[index]
            location = usb_info.serial or (
                f"{usb_info.bus or '?'}-{usb_info.device_number or '?'}"
            )
            add(
                f"usb:{usb_info.vendor_id}:{usb_info.product_id}:{location}",
                DetectedDevice(
                    transport=TRANSPORT_USB,
                    state="usb",
                    serial=(
                        usb_info.serial
                        if serial_authorized and usb_info.serial
                        else None
                    ),
                    vendor_id=usb_info.vendor_id,
                    product_id=usb_info.product_id,
                    manufacturer=usb_info.manufacturer
                    or vendor_for_id(usb_info.vendor_id),
                    model=usb_info.product,
                    product=usb_info.product,
                ),
            )

        # Dispositivos USB no Android identificados (p. ej. iPhone / Apple VID 05ac).
        # No se aplican filtros de ADB/fastboot: se muestran tal cual con TRANSPORT_USB.
        for index in apple_usb_indices:
            if index in used_usb:
                continue
            usb_info = usb_devices[index]
            location = usb_info.serial or (
                f"{usb_info.bus or '?'}-{usb_info.device_number or '?'}"
            )
            add(
                f"usb:{usb_info.vendor_id}:{usb_info.product_id}:{location}",
                DetectedDevice(
                    transport=TRANSPORT_USB,
                    state="usb",
                    serial=(
                        usb_info.serial
                        if serial_authorized and usb_info.serial
                        else None
                    ),
                    vendor_id=usb_info.vendor_id,
                    product_id=usb_info.product_id,
                    manufacturer=usb_info.manufacturer
                    or vendor_for_id(usb_info.vendor_id),
                    model=usb_info.product,
                    product=usb_info.product,
                ),
            )

        return tuple(observed)

    def _build_tool_status(
        self,
        adb_listing: AdbListing,
        fastboot_listing: FastbootListing,
        usb_listing: UsbListing,
    ) -> tuple[ToolStatus, ...]:
        adb_status = ToolStatus(
            "ADB",
            adb_listing.error is None,
            adb_listing.error or "disponible",
        )
        fastboot_status = ToolStatus(
            "Fastboot",
            fastboot_listing.error is None,
            fastboot_listing.error or "disponible",
        )
        usb_status = ToolStatus(
            "USB",
            usb_listing.error is None,
            usb_listing.error or "activo",
        )
        if self._hotplug.active:
            hotplug_status = ToolStatus("Hotplug USB", True, "monitor udev activo")
        elif self._hotplug.error:
            hotplug_status = ToolStatus(
                "Hotplug USB", True, f"solo polling ({self._hotplug.error})"
            )
        else:
            hotplug_status = ToolStatus("Hotplug USB", True, "polling periódico")
        return (adb_status, fastboot_status, usb_status, hotplug_status)

    def _update_history(
        self, observed: tuple[tuple[str, DetectedDevice], ...]
    ) -> None:
        now = _utc_now()
        current_keys = {key for key, _ in observed}

        for key, device in observed:
            session = self._sessions.get(key)
            if session is None:
                row_id = self._repo.insert_connection(device, connected_at=now)
                self._sessions[key] = _Session(row_id=row_id, last_device=device)
                self._audit.log(
                    "device_connected",
                    "ok",
                    target=device.label,
                    details=json.dumps(
                        {"transport": device.transport, "state": device.state},
                        ensure_ascii=False,
                    ),
                )
                logger.info(
                    "Dispositivo conectado: %s (%s, %s)",
                    device.label,
                    device.transport,
                    device.state,
                )
            elif session.last_device != device:
                self._repo.update_connection(session.row_id, device, updated_at=now)
                if session.last_device.state != device.state:
                    self._audit.log(
                        "device_state_changed",
                        "ok",
                        target=device.label,
                        details=json.dumps(
                            {
                                "transport": device.transport,
                                "from": session.last_device.state,
                                "to": device.state,
                            },
                            ensure_ascii=False,
                        ),
                    )
                    logger.info(
                        "Estado de dispositivo cambió: %s (%s → %s)",
                        device.label,
                        session.last_device.state,
                        device.state,
                    )
                session.last_device = device

        for key in [item for item in self._sessions if item not in current_keys]:
            session = self._sessions.pop(key)
            self._repo.close_connection(session.row_id, disconnected_at=now)
            self._audit.log(
                "device_disconnected",
                "ok",
                target=session.last_device.label,
                details=json.dumps(
                    {"transport": session.last_device.transport},
                    ensure_ascii=False,
                ),
            )
            logger.info(
                "Dispositivo desconectado: %s (%s)",
                session.last_device.label,
                session.last_device.transport,
            )
