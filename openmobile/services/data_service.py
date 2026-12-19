"""Servicio de gestión de datos: backups por app, explorador de archivos, APKs y restauración."""

from __future__ import annotations

import datetime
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
    """Entrada de backup registrada en SQLite (sin BLOBs)."""

    id: int
    package_name: str
    filename: str
    rel_path: str
    sha256: str
    size_bytes: int
    device_serial: str
    created_at: str
    backup_type: str = "apk"  # "apk" o "data"


@dataclass(frozen=True)
class FileMeta:
    name: str
    path: str
    is_dir: bool
    size: int
    permissions: str


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="microseconds")


class DataService:
    """Orquesta operaciones de datos, backups, APKs y explorador vía adb shell.

    rel_path se guarda siempre relativo al data_root (convención de almacenamiento
    híbrido), por ejemplo ``backups/com.example.app_SERIAL.apk``. Para recuperar el
    archivo real se usa ``storage.paths.data_root / entry.rel_path``.
    """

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

    # ------------------------------------------------------------------
    # Paquetes
    # ------------------------------------------------------------------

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

    # ------------------------------------------------------------------
    # Backups de APK
    # ------------------------------------------------------------------

    def _unique_filename(self, package_name: str, serial: str, suffix: str) -> str:
        """Genera un nombre de archivo único para evitar sobrescritura."""
        stamp = _utc_now().replace(":", "").replace("-", "").replace("+", "").replace(".", "")
        return f"{package_name}_{serial}_{suffix}_{stamp}.apk"

    def _atomic_write_from_pull(
        self, serial: str, apk_remote: str, dest_path: Path
    ) -> tuple[bool, str | None]:
        """Descarga el APK a un archivo .part y lo renombra atómicamente."""
        backup_dir = dest_path.parent
        backup_dir.mkdir(parents=True, exist_ok=True)
        part_path = backup_dir / f"{dest_path.name}.part"

        pull_res = self._runner(
            [self._executable, "-s", serial, "pull", apk_remote, str(part_path)],
            timeout=60.0,
        )
        if not pull_res.ok:
            part_path.unlink(missing_ok=True)
            return False, pull_res.error

        try:
            part_path.rename(dest_path)
        except OSError as exc:
            part_path.unlink(missing_ok=True)
            return False, str(exc)
        return True, None

    def _hash_and_size(self, path: Path) -> tuple[str, int]:
        """Calcula SHA-256 y tamaño por bloques de 8 MiB."""
        sha256_hash = hashlib.sha256()
        size_bytes = 0
        with open(path, "rb") as f:
            while chunk := f.read(8192 * 1024):
                sha256_hash.update(chunk)
                size_bytes += len(chunk)
        return sha256_hash.hexdigest(), size_bytes

    def _register_backup(
        self,
        package_name: str,
        filename: str,
        rel_path: str,
        checksum: str,
        size_bytes: int,
        serial: str,
        backup_type: str,
        now: str,
    ) -> AppBackupEntry:
        with self._db.connection:
            cursor = self._db.connection.execute(
                "INSERT INTO app_backups (package_name, filename, rel_path, sha256, size_bytes, device_serial, created_at, backup_type) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (package_name, filename, rel_path, checksum, size_bytes, serial, now, backup_type),
            )
            row_id = cursor.lastrowid
        self._audit.log(
            "app_backup",
            "ok",
            target=package_name,
            details=f"Backup {backup_type} guardado en {rel_path} ({size_bytes} bytes)",
        )
        return AppBackupEntry(
            id=int(row_id or 0),
            package_name=package_name,
            filename=filename,
            rel_path=rel_path,
            sha256=checksum,
            size_bytes=size_bytes,
            device_serial=serial,
            created_at=now,
            backup_type=backup_type,
        )

    def backup_app(self, serial: str, package_name: str) -> AppBackupEntry | None:
        """Realiza backup del APK de una aplicación al HDD y lo registra en SQLite sin BLOBs."""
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

        # 2. Descargar APK con nombre único y escritura atómica
        backup_dir = self._storage.paths.backup_dir
        now = _utc_now()
        filename = self._unique_filename(package_name, serial, "apk")
        rel_path = f"backups/{filename}"
        dest_path = backup_dir / filename

        ok_pull, err_pull = self._atomic_write_from_pull(serial, apk_remote, dest_path)
        if not ok_pull:
            self._audit.log("app_backup", "error", target=package_name, details=err_pull or "Fallo al descargar APK")
            return None

        checksum, size_bytes = self._hash_and_size(dest_path)
        return self._register_backup(
            package_name, filename, rel_path, checksum, size_bytes, serial, "apk", now
        )

    # ------------------------------------------------------------------
    # Backups de datos de aplicación (adb backup)
    # ------------------------------------------------------------------

    def backup_app_data(self, serial: str, package_name: str) -> AppBackupEntry | None:
        """Realiza backup de los datos de la aplicación con ``adb backup``.

        Si el dispositivo no soporta ``adb backup``, devuelve ``None`` sin
        simular datos. El archivo se guarda con nombre único y escritura atómica.
        """
        ok, err = self._check_auth_and_normal(serial)
        if not ok:
            logger.error("backup_app_data bloqueado: %s", err)
            return None

        backup_dir = self._storage.paths.backup_dir
        backup_dir.mkdir(parents=True, exist_ok=True)
        now = _utc_now()
        filename = self._unique_filename(package_name, serial, "data")
        filename = filename[:-4] + ".ab"  # reemplazar .apk por .ab
        rel_path = f"backups/{filename}"
        dest_path = backup_dir / filename
        part_path = backup_dir / f"{filename}.part"

        result = self._runner(
            [self._executable, "-s", serial, "backup", "-f", str(part_path), package_name],
            timeout=120.0,
        )
        if not result.ok:
            part_path.unlink(missing_ok=True)
            # El dispositivo puede no soportar adb backup; no es error crítico.
            logger.warning("adb backup no soportado para %s: %s", package_name, result.error)
            self._audit.log(
                "app_backup",
                "error",
                target=package_name,
                details=f"adb backup no soportado: {result.error}",
            )
            return None

        try:
            part_path.rename(dest_path)
        except OSError as exc:
            part_path.unlink(missing_ok=True)
            self._audit.log("app_backup", "error", target=package_name, details=str(exc))
            return None

        checksum, size_bytes = self._hash_and_size(dest_path)
        return self._register_backup(
            package_name, filename, rel_path, checksum, size_bytes, serial, "data", now
        )

    # ------------------------------------------------------------------
    # Listado y restauración
    # ------------------------------------------------------------------

    def list_backups(self) -> tuple[AppBackupEntry, ...]:
        """Lista todos los backups registrados en SQLite."""
        try:
            rows = self._db.connection.execute(
                "SELECT id, package_name, filename, rel_path, sha256, size_bytes, device_serial, created_at, backup_type "
                "FROM app_backups ORDER BY id DESC"
            ).fetchall()
        except Exception:
            logger.exception("Error al listar backups de app_backups")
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
                backup_type=str(row["backup_type"]) if row["backup_type"] else "apk",
            )
            for row in rows
        )

    def restore_backup(
        self, entry: AppBackupEntry, serial: str, confirmation_text: str
    ) -> bool:
        """Restaura un backup previa verificación de checksum y confirmación tipada."""
        ok, err = self._check_auth_and_normal(serial)
        if not ok:
            logger.error("restore_backup bloqueado: %s", err)
            return False

        expected = f"RESTAURAR {entry.package_name}"
        if confirmation_text != expected:
            self._audit.log("restore_backup", "error", target=entry.package_name, details="Confirmación tipada incorrecta")
            return False

        # rel_path es relativo al data_root (ej. 'backups/archivo.apk')
        real_path = self._storage.paths.data_root / entry.rel_path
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

        if entry.backup_type == "data":
            result = self._runner(
                [self._executable, "-s", serial, "restore", str(real_path)],
                timeout=120.0,
            )
            res_str = "ok" if result.ok else "error"
            details = result.stdout if result.ok else result.error
            self._audit.log("restore_backup", res_str, target=entry.package_name, details=details)
            return result.ok

        # Instalar APK vía adb install
        result = self._runner(
            [self._executable, "-s", serial, "install", "-r", str(real_path)],
            timeout=120.0,
        )
        res_str = "ok" if result.ok else "error"
        details = result.stdout if result.ok else result.error
        self._audit.log("restore_backup", res_str, target=entry.package_name, details=details)
        return result.ok

    # ------------------------------------------------------------------
    # Explorador de archivos
    # ------------------------------------------------------------------

    def explore_list(self, serial: str, remote_path: str) -> tuple[FileMeta, ...]:
        """Lista archivos y directorios vía adb shell ls -la, sin shell=True.

        El parseo es robusto frente a nombres con espacios y columnas extra.
        """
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
            parts = line.split()
            if len(parts) < 8:
                continue
            perms = parts[0]
            if perms[0] not in "-dl":
                continue
            try:
                size = int(parts[4])
            except ValueError:
                size = 0
            # Ubicar el campo de hora (contiene ':') para saber dónde empieza el nombre.
            time_idx = None
            for i in range(5, len(parts)):
                if ":" in parts[i]:
                    time_idx = i
                    break
            if time_idx is None:
                continue
            name = " ".join(parts[time_idx + 1 :])
            if name in (".", ".."):
                continue
            full_path = f"{remote_path.rstrip('/')}/{name}"
            files.append(
                FileMeta(
                    name=name,
                    path=full_path,
                    is_dir=perms.startswith("d"),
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
