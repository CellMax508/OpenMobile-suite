"""Utilidades ADB reales: shell, captura de pantalla y control de entrada.

No simula dispositivos: si ``adb`` falla o no hay dispositivo, devuelve el
error real para que la vista lo muestre. Las capturas se guardan en el HDD
(``data_root/attachments/screenshots``) y en modo limitado se rechazan sin
crear directorios.
"""

from __future__ import annotations

import datetime
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from openmobile.adapters.commands import (
    BinaryCommandRunner,
    CommandResult,
    CommandRunner,
    run_command,
    run_command_bytes,
)
from openmobile.core.storage import StorageManager
from openmobile.services.audit_service import AuditService

_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]+$")
_KEYCODE_RE = re.compile(r"^[A-Za-z0-9_]+$")
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True)
class ShellResult:
    """Resultado de un comando ejecutado vía ``adb shell``."""

    serial: str | None
    command: str
    ok: bool
    stdout: str
    stderr: str
    error: str | None


@dataclass(frozen=True)
class ScreenshotResult:
    """Captura de pantalla guardada en el HDD."""

    path: Path
    rel_path: str
    size_bytes: int
    sha256: str


def _validate_serial(serial: str | None) -> str | None:
    if serial is None:
        return None
    value = serial.strip()
    if not value or not _SERIAL_RE.match(value):
        raise ValueError(f"Serial inválido: {serial!r}")
    return value


class AndroidToolsService:
    """Ejecuta shell ADB, capturas de pantalla y eventos de entrada reales."""

    def __init__(
        self,
        storage: StorageManager,
        audit: AuditService,
        *,
        runner: CommandRunner = run_command,
        binary_runner: BinaryCommandRunner = run_command_bytes,
        executable: str = "adb",
        timeout: float = 15.0,
    ) -> None:
        self._storage = storage
        self._audit = audit
        self._runner = runner
        self._binary_runner = binary_runner
        self._executable = executable
        self._timeout = timeout

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _adb_args(self, serial: str | None, *tail: str) -> list[str]:
        args = [self._executable]
        if serial:
            args += ["-s", serial]
        args += list(tail)
        return args

    def _execute(
        self,
        action: str,
        serial: str | None,
        display_command: str,
        args: list[str],
    ) -> ShellResult:
        result: CommandResult = self._runner(args, timeout=self._timeout)
        self._audit.log(
            action,
            "ok" if result.ok else "error",
            target=serial or "default",
            details=display_command[:200],
        )
        return ShellResult(
            serial=serial,
            command=display_command,
            ok=result.ok,
            stdout=result.stdout,
            stderr=result.stderr,
            error=result.error,
        )

    # ------------------------------------------------------------------
    # Shell
    # ------------------------------------------------------------------

    def shell(self, serial: str | None, command: str) -> ShellResult:
        """Ejecuta ``adb [-s serial] shell <command>`` sin shell local."""
        clean_serial = _validate_serial(serial)
        cmd = command.strip()
        if not cmd:
            raise ValueError("El comando de shell no puede estar vacío")
        if "\x00" in command:
            raise ValueError("El comando contiene un byte nulo")
        args = self._adb_args(clean_serial, "shell", cmd)
        return self._execute("android.shell", clean_serial, cmd, args)

    # ------------------------------------------------------------------
    # Control de entrada
    # ------------------------------------------------------------------

    def tap(self, serial: str | None, x: int, y: int) -> ShellResult:
        """Envía un tap en (x, y) con ``adb shell input tap``."""
        clean_serial = _validate_serial(serial)
        if x < 0 or y < 0:
            raise ValueError("Las coordenadas deben ser enteros >= 0")
        display = f"input tap {x} {y}"
        args = self._adb_args(clean_serial, "shell", "input", "tap", str(x), str(y))
        return self._execute("android.tap", clean_serial, display, args)

    def swipe(
        self,
        serial: str | None,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        duration_ms: int = 300,
    ) -> ShellResult:
        """Envía un swipe con ``adb shell input swipe``."""
        clean_serial = _validate_serial(serial)
        if min(x1, y1, x2, y2) < 0:
            raise ValueError("Las coordenadas deben ser enteros >= 0")
        if not 1 <= duration_ms <= 60000:
            raise ValueError("La duración debe estar entre 1 y 60000 ms")
        display = f"input swipe {x1} {y1} {x2} {y2} {duration_ms}"
        args = self._adb_args(
            clean_serial,
            "shell",
            "input",
            "swipe",
            str(x1),
            str(y1),
            str(x2),
            str(y2),
            str(duration_ms),
        )
        return self._execute("android.swipe", clean_serial, display, args)

    def keyevent(self, serial: str | None, keycode: str) -> ShellResult:
        """Envía una tecla con ``adb shell input keyevent``."""
        clean_serial = _validate_serial(serial)
        key = keycode.strip()
        if not _KEYCODE_RE.match(key):
            raise ValueError(f"Keycode inválido: {keycode!r}")
        display = f"input keyevent {key}"
        args = self._adb_args(clean_serial, "shell", "input", "keyevent", key)
        return self._execute("android.keyevent", clean_serial, display, args)

    # ------------------------------------------------------------------
    # Captura de pantalla
    # ------------------------------------------------------------------

    def screenshot(self, serial: str | None = None) -> ScreenshotResult:
        """Captura la pantalla con ``adb exec-out screencap -p`` y la guarda en el HDD."""
        clean_serial = _validate_serial(serial)
        if self._storage.limited_mode:
            raise RuntimeError(
                "Modo limitado: el HDD no está disponible; no se pueden guardar capturas."
            )
        args = self._adb_args(clean_serial, "exec-out", "screencap", "-p")
        result = self._binary_runner(args, timeout=self._timeout)
        if not result.ok:
            error = result.error or "No se pudo capturar la pantalla"
            self._audit.log(
                "android.screenshot",
                "error",
                target=clean_serial or "default",
                details=error[:200],
            )
            raise RuntimeError(error)
        data = result.stdout
        if not data.startswith(_PNG_SIGNATURE):
            self._audit.log(
                "android.screenshot",
                "error",
                target=clean_serial or "default",
                details="salida no PNG",
            )
            raise RuntimeError(
                "La salida de adb no es un PNG válido (¿dispositivo autorizado?)"
            )

        target_dir = self._storage.paths.attachments_dir / "screenshots"
        target_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        safe_serial = (
            re.sub(r"[^A-Za-z0-9._-]", "_", clean_serial) if clean_serial else "device"
        )
        path = target_dir / f"screenshot_{safe_serial}_{stamp}.png"
        counter = 1
        while path.exists():
            path = target_dir / f"screenshot_{safe_serial}_{stamp}_{counter}.png"
            counter += 1
        path.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        rel_path = f"attachments/screenshots/{path.name}"
        self._audit.log(
            "android.screenshot",
            "ok",
            target=rel_path,
            details=f"size={len(data)} sha256={digest[:16]}",
        )
        return ScreenshotResult(
            path=path,
            rel_path=rel_path,
            size_bytes=len(data),
            sha256=digest,
        )
