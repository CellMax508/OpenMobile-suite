"""Adaptador Fastboot: consulta dispositivos con subprocesos."""

from __future__ import annotations

from openmobile.adapters.commands import CommandRunner, run_command
from openmobile.core.device import FastbootDevice, FastbootListing
from openmobile.core.platform_support import resolve_fastboot


def parse_fastboot_devices(output: str) -> tuple[FastbootDevice, ...]:
    """Interpreta la salida de ``fastboot devices``.

    Cada línea válida tiene el formato ``<serial>\\tfastboot`` (o espacios).
    Se ignoran líneas vacías y mensajes de espera.
    """
    devices: list[FastbootDevice] = []
    for raw_line in output.splitlines():
        parts = raw_line.strip().split()
        if len(parts) >= 2 and parts[1] == "fastboot":
            devices.append(FastbootDevice(serial=parts[0], state="fastboot"))
    return tuple(devices)


class FastbootAdapter:
    """Consulta ``fastboot devices`` sin asumir que el binario está instalado."""

    def __init__(
        self,
        runner: CommandRunner = run_command,
        *,
        executable: str | None = None,
        timeout: float = 5.0,
    ) -> None:
        self._runner = runner
        self._executable = executable or resolve_fastboot()
        self._timeout = timeout

    def list_devices(self) -> FastbootListing:
        """Devuelve los dispositivos en Fastboot o un error controlado."""
        result = self._runner(
            [self._executable, "devices"], timeout=self._timeout
        )
        if not result.ok:
            return FastbootListing(
                error=result.error or "No se pudo consultar fastboot"
            )
        return FastbootListing(devices=parse_fastboot_devices(result.stdout))
