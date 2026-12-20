# Soporte de plataformas — OpenMobile Suite

> Matriz de plataformas soportadas, rutas, ejecutables y notas de empaquetado.
> El estado de CI (verificado) se distingue del estado teórico (no verificado en esta versión).

## Resumen

| Plataforma | Estado | Backend USB | Empaquetado | Python | PySide6 | QtPdf |
|---|---|---|---|---|---|---|
| Linux (Debian 13) | ✅ Verificado en CI | pyudev | `.deb` | 3.13 | 6.12 | Sí |
| Linux (RPM/Fedora/openSUSE) | 🧪 Definido en CI (sin verificar) | pyudev | `.rpm` (spec) | 3.13 | 6.12 | Sí |
| Linux (Arch) | 🧪 Definido en CI (sin verificar) | pyudev | `PKGBUILD` | 3.13 | 6.12 | Sí |
| Linux (AppImage) | 🧪 Definido en CI (sin verificar) | pyudev | AppImage | 3.13 | 6.12 | Sí |
| Linux (Flatpak) | 📋 Teórico | pyudev | Flatpak manifest | 3.13 | 6.12 | Sí |
| Windows 10/11 (x64) | 🧪 Definido en CI (sin verificar) | SetupAPI/CfgMgr32 | PyInstaller ZIP + NSIS/Inno | 3.13 | 6.12 | Sí |
| Windows 8 / 8.1 | ❌ No soportado | — | — | — | — | — |
| Windows 7 | ❌ No soportado | — | — | — | — | — |
| macOS | 📋 Teórico | — | — | 3.13 | 6.12 | — |

**Windows 7 y 8/8.1 no son soportados en esta versión.** Python 3.13, PySide6 6.12 y QtPdf no admiten esas versiones. Al iniciar en Windows < 10 la aplicación muestra un mensaje claro y sale limpiamente (código 1, sin traceback). Consulte [docs/WINDOWS_LEGACY.md](WINDOWS_LEGACY.md) para el plan de puerto legacy separado.

## Backend USB por plataforma

- **Linux:** `pyudev` sobre udev. Enumeración en caliente mediante monitor `pyudev.MonitorObserver` con polling periódico de respaldo (2 s).
- **Windows:** `SetupAPI` + `CfgMgr32` vía `ctypes` (`openmobile/adapters/usb_windows.py`). Nunca importa `pyudev`. Hotplug implementado como polling periódico (sin hilo de mensajes de Windows para `RegisterDeviceNotification`).

## Rutas por defecto

| Ruta | Linux | Windows | Variable de entorno |
|---|---|---|---|
| Datos (DB, logs, NVMe) | `~/.local/share/openmobile-suite` | `%APPDATA%\OpenMobileSuite` | `OPENMOBILE_LOCAL_SHARE` |
| Volumen de archivos (HDD) | `/mnt/datos/openmobile-suite` | `%LOCALAPPDATA%\OpenMobileSuite\data` | `OPENMOBILE_DATA_ROOT` |
| Caché | `~/.cache/openmobile-suite` | `%LOCALAPPDATA%\OpenMobileSuite\cache` | `OPENMOBILE_CACHE_DIR` |
| Plugins de usuario | `${XDG_DATA_HOME:-~/.local/share}/openmobile-suite/plugins` | `%APPDATA%\OpenMobileSuite\plugins` | `OPENMOBILE_PLUGINS_DIR` |

Todas las rutas admiten override mediante variable de entorno. Si el volumen de datos no está disponible, la aplicación entra en **modo limitado** (sin crear directorios bajo `/` ni `C:\`).

## Ejecutables y nombres de archivo

| Ítem | Linux | Windows |
|---|---|---|
| Lanzador | `/usr/bin/openmobile-suite` | `openmobile-suite.exe` |
| Ejecutable Python | `python3 -m openmobile` | `python -m openmobile` o `openmobile-suite.exe` (PyInstaller) |
| Ícono | `openmobile-suite.svg` | `openmobile-suite.ico` |
| Entrada de escritorio | `openmobile-suite.desktop` | — |
| ADB | `adb` | `adb.exe` (PATH o `platform-tools`) |
| Fastboot | `fastboot` | `fastboot.exe` (PATH o `platform-tools`) |

## Empaquetado por plataforma

### Linux — .deb (Debian 13, verificado en CI)

Script: `scripts/build_deb.sh`. Instala código en `/opt/openmobile-suite`, lanzador en `/usr/bin/openmobile-suite`, `.desktop` en `/usr/share/applications`, ícono SVG en `/usr/share/icons/hicolor/scalable/apps`, docs y licencia en `/usr/share/doc/openmobile-suite`. Metadata en `debian/`.

Resultado: `dist/openmobile-suite_0.1.0_all.deb`.

### Linux — .rpm (Fedora / openSUSE, en CI)

Script: `scripts/build_rpm.sh`. Spec: `packaging/rpm/openmobile-suite.spec`. Instala en `/opt/openmobile-suite`, lanzador en `/usr/bin`, `.desktop`, ícono y docs. Se construye en el job `rpm` de CI (pendiente de la primera corrida real).

### Linux — Arch (en CI)

`packaging/arch/PKGBUILD`. Instala desde código fuente con `makepkg`. Dependencias del repositorio Arch: `python`, `pyside6`, `python-pyudev`; `android-tools` (ADB/Fastboot) es opcional.

### Linux — AppImage (en CI)

Script: `scripts/build_appimage.sh`. Genera un bundle con PyInstaller (Python 3.13 + PySide6 6.12 + QtPdf) y lo empaqueta en el AppImage, por lo que es portable entre distribuciones. Resultado: `OpenMobileSuite-<version>-x86_64.AppImage`. Se construye en el job `appimage` de CI (pendiente de la primera corrida real).

### Linux — Flatpak (teórico)

Manifest Flatpak con runtime Freedesktop, módulos Python vía `pip`, permisos de dispositivo USB (udev). Pendiente de manifiesto y CI.

### Windows — PyInstaller (en CI)

Spec: `packaging/windows/openmobile-suite.spec`. Script: `scripts/build_windows.ps1` (y `.py`). Resultado ZIP: `OpenMobileSuite-<version>-windows-x64.zip`, instalador opcional NSIS/Inno. Requiere Windows 10 1809+ o 11, x64, VC++ Redist redistribuible. `adb`/`fastboot` opcionales (se buscan en PATH o Android SDK `platform-tools`).

## Matriz de CI

| Job | Runner | Verifica |
|---|---|---|
| `test` | ubuntu-latest | ruff, mypy, pytest (offscreen), demo.sh |
| `deb` | ubuntu-latest | build_deb.sh + artefacto .deb |
| `rpm` | ubuntu-latest | build_rpm.sh + spec, artefacto .rpm |
| `arch` | archlinux:base-devel (contenedor) | PKGBUILD con namcap |
| `appimage` | ubuntu-latest | build_appimage.sh + artefacto AppImage |
| `windows` | windows-latest | ruff, mypy, pytest offscreen, PyInstaller, smoke test --version/--self-test, ZIP artefacto |

Los jobs marcados como "sin verificar" están definidos en `.github/workflows/ci.yml` pero aún no se han ejecutado en GitHub Actions.

## Requisitos del sistema (Windows 10/11)

- Windows 10 (versión 1809 / build 10.0.17763 o posterior) o Windows 11, arquitectura x64.
- Python 3.13 (instalado por el usuario o incluido en el paquete PyInstaller).
- Microsoft Visual C++ Redistributable (x64) para runtime de Python.
- `adb` y `fastboot` opcionales: se resuelven desde PATH o desde `platform-tools` del Android SDK.
- Acceso USB: ejecutar como usuario normal; los dispositivos Android requieren depuración USB habilitada.

## Notas de soporte

- No se usa Electron, ni QtWebEngine, ni Docker.
- No se requiere `sudo` en tiempo de ejecución.
- No se simula hardware: si no hay dispositivo real, las vistas muestran estado vacío real.
- Sin telemetría ni dependencias privativas. Toda la pila es de código abierto bajo GPL-3.0-only o compatibles.
- El soporte de Windows 7/8 queda fuera de alcance de esta versión (ver [docs/WINDOWS_LEGACY.md](WINDOWS_LEGACY.md)).
