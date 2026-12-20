"""Ejecución segura de herramientas externas (adb, fastboot)."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from openmobile.core.platform_support import CREATE_NO_WINDOW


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


@dataclass(frozen=True)
class BinaryCommandResult:
    """Resultado de un subproceso cuya salida es binaria (p. ej. screencap)."""

    ok: bool
    stdout: bytes = b""
    stderr: str = ""
    error: str | None = None


class BinaryCommandRunner(Protocol):
    """Inyectable en tests para comandos con salida binaria."""

    def __call__(self, args: Sequence[str], *, timeout: float) -> BinaryCommandResult: ...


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
            creationflags=CREATE_NO_WINDOW,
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


def run_command_bytes(args: Sequence[str], *, timeout: float = 10.0) -> BinaryCommandResult:
    """Ejecuta un comando con salida binaria, sin ``shell=True``."""
    executable = args[0] if args else ""
    try:
        completed = subprocess.run(
            list(args),
            timeout=timeout,
            capture_output=True,
            check=False,
            creationflags=CREATE_NO_WINDOW,
        )
    except FileNotFoundError:
        return BinaryCommandResult(
            ok=False,
            error=f"'{executable}' no está instalado o no está en PATH",
        )
    except subprocess.TimeoutExpired:
        return BinaryCommandResult(
            ok=False,
            error=f"Tiempo de espera agotado ejecutando '{executable}'",
        )
    except OSError as exc:
        return BinaryCommandResult(
            ok=False,
            error=f"No se pudo ejecutar '{executable}': {exc}",
        )

    stderr_text = completed.stderr.decode("utf-8", errors="replace")
    error: str | None = None
    if completed.returncode != 0:
        error = (
            stderr_text.strip()
            or f"'{executable}' terminó con código {completed.returncode}"
        )
    return BinaryCommandResult(
        ok=completed.returncode == 0,
        stdout=completed.stdout,
        stderr=stderr_text,
        error=error,
    )
