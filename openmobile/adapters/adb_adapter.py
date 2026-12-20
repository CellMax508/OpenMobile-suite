"""Adaptador ADB: consulta dispositivos y propiedades con subprocesos."""

from __future__ import annotations

from openmobile.adapters.commands import CommandRunner, run_command
from openmobile.core.device import AdbDevice, AdbListing
from openmobile.core.platform_support import resolve_adb


def parse_adb_devices(output: str) -> tuple[AdbDevice, ...]:
    """Interpreta la salida de ``adb devices -l``.

    Ignora líneas de daemon, encabezados y errores. Cada dispositivo queda con
    su serial, estado y atributos ``clave:valor``.
    """
    devices: list[AdbDevice] = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if (
            not line
            or line.startswith("*")
            or line.startswith("List of devices")
            or line.startswith("adb:")
            or line.startswith("error:")
        ):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        attributes: dict[str, str] = {}
        for token in parts[2:]:
            if ":" in token:
                key, value = token.split(":", 1)
                attributes[key] = value
        devices.append(AdbDevice(serial=serial, state=state, attributes=attributes))
    return tuple(devices)


def parse_getprop(output: str) -> dict[str, str]:
    """Interpreta la salida de ``getprop`` (``[clave]: [valor]``)."""
    properties: dict[str, str] = {}
    for raw_line in output.splitlines():
        line = raw_line.strip()
        marker = "]: ["
        if not line.startswith("[") or marker not in line or not line.endswith("]"):
            continue
        key, _, remainder = line[1:].partition(marker)
        value = remainder[:-1]
        if key:
            properties[key] = value
    return properties


class AdbAdapter:
    """Consulta ``adb devices -l`` y ``adb -s <serial> shell getprop``."""

    def __init__(
        self,
        runner: CommandRunner = run_command,
        *,
        executable: str | None = None,
        timeout: float = 5.0,
    ) -> None:
        self._runner = runner
        self._executable = executable or resolve_adb()
        self._timeout = timeout

    def list_devices(self) -> AdbListing:
        """Devuelve los dispositivos reportados por ADB o un error controlado."""
        result = self._runner(
            [self._executable, "devices", "-l"], timeout=self._timeout
        )
        if not result.ok:
            return AdbListing(error=result.error or "No se pudo consultar adb")
        return AdbListing(devices=parse_adb_devices(result.stdout))

    def getprop(self, serial: str) -> tuple[dict[str, str], str | None]:
        """Lee las propiedades del dispositivo indicado."""
        result = self._runner(
            [self._executable, "-s", serial, "shell", "getprop"],
            timeout=self._timeout,
        )
        if not result.ok:
            return {}, result.error or "No se pudo consultar getprop"
        return parse_getprop(result.stdout), None
