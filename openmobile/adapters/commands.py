"""Ejecución segura de herramientas externas (adb, fastboot)."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CommandResult:
    """Resultado de ejecutar un subproceso sin shell."""

    ok: bool
    stdout: str = ""
    stderr: str = ""
    error: str | None = None


class CommandRunner(Protocol):
    """Inyectable en tests para simular salidas de adb/fastboot."""

    def __call__(self, args: Sequence[str], *, timeout: float) -> CommandResult: ...


def run_command(args: Sequence[str], *, timeout: float = 5.0) -> CommandResult:
    """Ejecuta un comando con lista de argumentos, timeout y sin ``shell=True``."""
    executable = args[0] if args else ""
    try:
        completed = subprocess.run(
            list(args),
            timeout=timeout,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return CommandResult(
            ok=False,
            error=f"'{executable}' no está instalado o no está en PATH",
        )
    except subprocess.TimeoutExpired:
        return CommandResult(
            ok=False,
            error=f"Tiempo de espera agotado ejecutando '{executable}'",
        )
    except OSError as exc:
        return CommandResult(
            ok=False,
            error=f"No se pudo ejecutar '{executable}': {exc}",
        )

    error: str | None = None
    if completed.returncode != 0:
        error = (
            completed.stderr.strip()
            or f"'{executable}' terminó con código {completed.returncode}"
        )
    return CommandResult(
        ok=completed.returncode == 0,
        stdout=completed.stdout,
        stderr=completed.stderr,
        error=error,
    )
