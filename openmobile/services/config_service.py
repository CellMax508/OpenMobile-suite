"""Servicio de configuración persistida en la tabla ``config``."""

from __future__ import annotations

from openmobile.adapters.sqlite_adapter import SQLiteAdapter

SERIAL_AUTHORIZATION_KEY = "device.serial_authorized"


class ConfigService:
    """Acceso tipado a la configuración clave-valor de la aplicación."""

    def __init__(self, db: SQLiteAdapter) -> None:
        self._db = db

    def serial_authorized(self) -> bool:
        """True si el usuario autorizó mostrar y registrar el número de serie."""
        return self._db.get_config(SERIAL_AUTHORIZATION_KEY, "0") == "1"

    def set_serial_authorized(self, authorized: bool) -> None:
        """Persiste la autorización de serial (por defecto está desactivada)."""
        self._db.set_config(SERIAL_AUTHORIZATION_KEY, "1" if authorized else "0")
