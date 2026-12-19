"""Servicio de gestión de datos: backups por app, explorador de archivos, APKs y restauración."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path

from openmobile.adapters.commands import CommandRunner, run_command
from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.storage import StorageManager
from openmobile.services.audit_service import AuditService
from openmobile.services.device_service import DeviceService

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AppBackupEntry:
    id: int
    package_name: str
    filename: str
    rel_path: str
    sha256: str
    size_bytes: int
    device_serial: str
    created_at: str


@dataclass(frozen=True)
class FileMeta:
    name: str
    path: str
    is_dir: bool
    size: int
    permissions: str


class DataService:
    """Orquesta operaciones de datos, backups, APKs y explorador vía adb shell."""

    def __init__(
        self,
        storage: StorageManager,
        db: SQLiteAdapter,
        audit: AuditService,
        device_service: DeviceService,
        *,
        runner: CommandRunner = run_command,
        executable: str = "adb",
    ) -> None:
        self._storage = storage
        self._db = db
        self._audit = audit
        self._device_service = device_service
        self._runner = runner
        self._executable = executable

    def _check_auth_and_normal(self, serial: str) -> tuple[bool, str | None]:
        if self._storage.limited_mode:
            return False, "Modo limitado: almacenamiento de volumen no disponible"
        if not self._device_service.serial_authorized:
            return False, "Serial no autorizado para operar"
        if not serial:
            return False, "Ningún dispositivo seleccionado o serial vacío"
        return True, None

    def list_packages(self, serial: str) -> tuple[str, ...]:
        """Lista los paquetes instalados en el dispositivo (adb shell pm list packages)."""
        ok, err = self._check_auth_and_normal(serial)
        if not ok:
            logger.warning("list_packages bloqueado: %s", err)
            return ()

        result = self._runner(
            [self._executable, "-s", serial, "shell", "pm", "list", "packages"],
            timeout=10.0,
        )
        if not result.ok:
            logger.error("Error al listar paquetes: %s", result.error)
            return ()

        packages = []
        for line in result.stdout.splitlines():
            line = line.strip()
            if line.startswith("package:"):
                pkg = line[len("package:") :].strip()
                if pkg:
                    packages.append(pkg)
        return tuple(packages)

    def backup_app(self, serial: str, package_name: str) -> AppBackupEntry | None:
        """Realiza backup de una aplicación al HDD y lo registra en SQLite sin BLOBs."""
        ok, err = self._check_auth_and_normal(serial)
        if not ok:
            logger.error("backup_app bloqueado: %s", err)
            return None

        # 1. Obtener ruta del APK del paquete
        res_path = self._runner(
            [self._executable, "-s", serial, "shell", "pm", "path", package_name],
            timeout=10.0,
        )
        if not res_path.ok or not res_path.stdout.strip():
            self._audit.log("app_backup", "error", target=package_name, details="No se pudo obtener la ruta del APK")
            return None

        apk_remote = ""
        for line in res_path.stdout.splitlines():
            line = line.strip()
            if line.startswith("package:"):
                apk_remote = line[len("package:") :].strip()
                break

        if not apk_remote:
            self._audit.log("app_backup", "error", target=package_name, details="APK remoto no encontrado")
            return None

        # 2. Descargar APK al directorio de backups temporal/final
        backup_dir = self._storage.paths.backup_dir
        backup_dir.mkdir(parents=True, exist_ok=True)

        filename = f"{package_name}_{serial}.apk"
        dest_path = backup_dir / filename
        part_path = backup_dir / f"{filename}.part"

        pull_res = self._runner(
            [self._executable, "-s", serial, "pull", apk_remote, str(part_path)],
            timeout=60.0,
        )
        if not pull_res.ok:
            if part_path.exists():
                part_path.unlink(missing_ok=True)
            self._audit.log("app_backup", "error", target=package_name, details=pull_res.error)
            return None

        # Calcular SHA-256 y tamaño por bloques
        sha256_hash = hashlib.sha256()
        size_bytes = 0
        try:
            with open(part_path, "rb") as f:
                while chunk := f.read(8192 * 1024):
                    sha256_hash.update(chunk)
                    size_bytes += len(chunk)
            part_path.rename(dest_path)
        except OSError as exc:
            if part_path.exists():
                part_path.unlink(missing_ok=True)
            self._audit.log("app_backup", "error", target=package_name, details=str(exc))
            return None

        checksum = sha256_hash.hexdigest()
        rel_path = f"backups/{filename}"

        # Registrar en SQLite
        import datetime
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

        with self._db.connection:
            cursor = self._db.connection.execute(
                "INSERT INTO app_backups (package_name, filename, rel_path, sha256, size_bytes, device_serial, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (package_name, filename, rel_path, checksum, size_bytes, serial, now),
            )
            row_id = cursor.lastrowid

        self._audit.log("app_backup", "ok", target=package_name, details=f"Backup guardado en {rel_path} ({size_bytes} bytes)")
        return AppBackupEntry(
            id=int(row_id or 0),
            package_name=package_name,
            filename=filename,
            rel_path=rel_path,
            sha256=checksum,
            size_bytes=size_bytes,
            device_serial=serial,
            created_at=now,
        )

    def list_backups(self) -> tuple[AppBackupEntry, ...]:
        """Lista todos los backups registrados en SQLite."""
        try:
            rows = self._db.connection.execute(
                "SELECT id, package_name, filename, rel_path, sha256, size_bytes, device_serial, created_at "
                "FROM app_backups ORDER BY id DESC"
            ).fetchall()
        except Exception:
            return ()

        return tuple(
            AppBackupEntry(
                id=int(row["id"]),
                package_name=str(row["package_name"]),
                filename=str(row["filename"]),
                rel_path=str(row["rel_path"]),
                sha256=str(row["sha256"]),
                size_bytes=int(row["size_bytes"]),
                device_serial=str(row["device_serial"]),
                created_at=str(row["created_at"]),
            )
            for row in rows
        )

    def restore_backup(
        self, entry: AppBackupEntry, serial: str, confirmation_text: str
    ) -> bool:
        """Restaura un backup (instala APK) previa verificación de checksum y confirmación tipada."""
        ok, err = self._check_auth_and_normal(serial)
        if not ok:
            logger.error("restore_backup bloqueado: %s", err)
            return False

        expected = f"RESTAURAR {entry.package_name}"
        if confirmation_text != expected:
            self._audit.log("restore_backup", "error", target=entry.package_name, details="Confirmación tipada incorrecta")
            return False

        # Nota: rel_path es relativo a data_root según convención, ej. 'backups/...'
        real_path = self._storage.paths.backup_dir.parent / entry.rel_path
        if not real_path.exists():
            self._audit.log("restore_backup", "error", target=entry.package_name, details="Archivo de backup no encontrado en HDD")
            return False

        # Verificar checksum
        sha256_hash = hashlib.sha256()
        with open(real_path, "rb") as f:
            while chunk := f.read(8192 * 1024):
                sha256_hash.update(chunk)
        current_checksum = sha256_hash.hexdigest()
        if current_checksum != entry.sha256:
            self._audit.log("restore_backup", "error", target=entry.package_name, details="Checksum SHA-256 no coincide")
            return False

        # Instalar APK vía adb install
        result = self._runner(
            [self._executable, "-s", serial, "install", "-r", str(real_path)],
            timeout=120.0,
        )
        res_str = "ok" if result.ok else "error"
        details = result.stdout if result.ok else result.error
        self._audit.log("restore_backup", res_str, target=entry.package_name, details=details)
        return result.ok

    def explore_list(self, serial: str, remote_path: str) -> tuple[FileMeta, ...]:
        """Lista archivos y directorios vía adb shell ls -la, sin shell=True."""
        ok, err = self._check_auth_and_normal(serial)
        if not ok:
            return ()

        # Validación básica para evitar inyección en ruta
        if ";" in remote_path or "&" in remote_path or "|" in remote_path or "`" in remote_path:
            return ()

        result = self._runner(
            [self._executable, "-s", serial, "shell", "ls", "-la", remote_path],
            timeout=10.0,
        )
        if not result.ok:
            return ()

        files = []
        for line in result.stdout.splitlines():
            line = line.strip()
            if not line or line.startswith("total") or line.startswith("adb:"):
                continue
            parts = line.split(maxsplit=8)
            if len(parts) >= 8:
                perms = parts[0]
                size_str = parts[4]
                name = parts[7]
                if name in (".", ".."):
                    continue
                is_dir = perms.startswith("d")
                try:
                    size = int(size_str)
                except ValueError:
                    size = 0
                full_path = f"{remote_path.rstrip('/')}/{name}"
                files.append(
                    FileMeta(
                        name=name,
                        path=full_path,
                        is_dir=is_dir,
                        size=size,
                        permissions=perms,
                    )
                )
        return tuple(files)

    def pull_file(self, serial: str, remote_path: str, local_path: Path) -> bool:
        """Descarga un archivo vía adb pull."""
        ok, err = self._check_auth_and_normal(serial)
        if not ok:
            return False
        result = self._runner(
            [self._executable, "-s", serial, "pull", remote_path, str(local_path)],
            timeout=60.0,
        )
        return result.ok

    def push_file(self, serial: str, local_path: Path, remote_path: str) -> bool:
        """Sube un archivo vía adb push."""
        ok, err = self._check_auth_and_normal(serial)
        if not ok:
            return False
        result = self._runner(
            [self._executable, "-s", serial, "push", str(local_path), remote_path],
            timeout=60.0,
        )
        return result.ok

    def install_apk(self, serial: str, apk_path: Path) -> tuple[bool, str]:
        """Instala un APK en el dispositivo (adb install)."""
        ok, err = self._check_auth_and_normal(serial)
        if not ok:
            return False, err or "Operación bloqueada"
        result = self._runner(
            [self._executable, "-s", serial, "install", "-r", str(apk_path)],
            timeout=120.0,
        )
        return result.ok, result.error or result.stdout

    def uninstall_app(self, serial: str, package_name: str) -> tuple[bool, str]:
        """Desinstala un paquete del dispositivo (adb uninstall)."""
        ok, err = self._check_auth_and_normal(serial)
        if not ok:
            return False, err or "Operación bloqueada"
        result = self._runner(
            [self._executable, "-s", serial, "uninstall", package_name],
            timeout=30.0,
        )
        return result.ok, result.error or result.stdout
