# OpenMobile Suite

[![Licencia: GPL-3.0-only](https://img.shields.io/badge/licencia-GPL--3.0--only-blue.svg)](LICENSE)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![PySide6 6.12](https://img.shields.io/badge/Qt-PySide6_6.12-41CD52?logo=qt&logoColor=white)
![Plataforma: Debian 13](https://img.shields.io/badge/plataforma-Debian_13-A81D33?logo=debian&logoColor=white)
![Paquetes: .deb .rpm Arch AppImage Windows](https://img.shields.io/badge/paquetes-.deb%20.rpm%20Arch%20AppImage%20Windows-555.svg)

Suite de escritorio libre para diagnóstico, gestión de firmware, backup de datos
y servicio técnico de dispositivos móviles Android. Escrita en **Python 3.13**
con **PySide6 (Qt 6.12)** y **SQLite**. Pensada para ejecutarse como usuario
normal en Debian 13, sin Electron, QtWebEngine, Docker ni `sudo`.

> **Estado:** versión **0.1.0**, funcionalidad completa (etapas 1–10),
> empaquetado nativo `.deb` (Debian 13), `.rpm` (Fedora/openSUSE), Arch
> PKGBUILD, AppImage portable y Windows 10/11 (PyInstaller); pruebas
> automatizadas, benchmark y documentación.

## Características

- **11 secciones integradas:** Inicio, Dispositivos, Diagnóstico, Firmware,
  Administrador de datos, Herramientas Android, Laboratorio multimarca,
  Electrónica, Servicio técnico, Recuperación y Configuración.
- **Detección real de dispositivos:** ADB, Fastboot y USB (pyudev), con historial
  de conexiones y auditoría en SQLite.
- **Diagnóstico y firmware:** catálogo y flasheo con `adb`/`fastboot` del
  sistema, sin descargas automáticas de firmware.
- **Recuperación asistida (unbricking):** sección **Recuperación** con
  diagnóstico por VID/PID/modo, matriz de capacidades honesta y ejecución
  confirmada con `adb` (sideload/reinicio), `fastboot` (flash/update/wipe/
  unlock) y `heimdall`/`qdl` si están instalados. EDL MediaTek/Unisoc, LG y
  iPhone (Recovery/DFU) son solo diagnóstico y guía oficial. No se saltea FRP,
  Activation Lock ni firma de firmware; ver
  [docs/RECUPERACION.md](docs/RECUPERACION.md).
- **Administrador de datos:** backups y restauración de aplicaciones, gestión de
  APK y explorador de archivos vía `adb shell`.
- **Herramientas Android:** shell ADB, captura de pantalla PNG
  (`adb exec-out screencap -p`), control de entrada (tap, swipe y teclas).
- **Laboratorio multimarca:** 9 plugins integrados — Motorola, Google Pixel,
  Samsung, Xiaomi, OnePlus, OPPO/realme, Sony, Nothing y Apple/iPhone. Apple se
  detecta por USB (`05ac`) y muestra una guía informativa; la suite no flashea
  ni restaura iPhones.
- **Plugins de usuario:** instalación de plugins propios desde Configuración
  (archivo `.py` o paquete), con validación, auditoría y análisis de errores.
  Ver [docs/PLUGINS.md](docs/PLUGINS.md).
- **Electrónica:** visor de PDF con QtPdf, imágenes y Gerber, con capas,
  zoom/pan y marcadores persistentes.
- **Servicio técnico:** CRM de clientes, equipos, órdenes de trabajo, repuestos
  e informes CSV/PDF.
- **Almacenamiento híbrido:** SQLite y caché en NVMe; firmware, backups,
  adjuntos, Gerber y exportaciones en HDD. Modo limitado automático si el HDD no
  está disponible.
- **Tema oscuro** de alto contraste y empaquetado `.deb` nativo con lanzador,
  entrada `.desktop` e ícono SVG.
- **Rendimiento:** arranque ~0,5 s y ~55 MB de RSS (objetivos: <3 s y <300 MB).

## Requisitos

- **Debian 13 (Trixie) o compatible** (recomendado): arquitectura `amd64`/`all`,
  Python 3.13, PySide6 6.12 (`PySide6-Essentials` y `PySide6-Pdf`/QtPdf),
  `pyudev`.
- **Fedora / openSUSE (.rpm):** Python 3.13+, PySide6 6.12, `pyudev`, `adb` y
  `fastboot`.
- **Arch Linux (PKGBUILD):** `python>=3.13`, `python-pyside6`,
  `python-pyudev`, `android-tools`.
- **AppImage portable:** ninguna dependencia de sistema (incluye todo).
- **Windows 10/11:** Python 3.13 no es necesario para el usuario final (el
  ejecutable de PyInstaller lo incluye); requiere Windows 10 o 11. Windows 7/8
  no son soportados — ver `docs/WINDOWS_LEGACY.md`.
- Opcional para trabajar con dispositivos reales: `adb` y `fastboot` del
  sistema y pertenecer al grupo `plugdev` (Linux).
- Para el paquete `.deb`: `python3-pyside6.qtwidgets`, `python3-pyside6.qtgui`,
  `python3-pyside6.qtpdf` y `python3-pyudev` del sistema.

## Instalación

### Paquete `.deb` (recomendado)

```bash
sudo apt install ./dist/openmobile-suite_0.1.0_all.deb
```

Luego abrí **OpenMobile Suite** desde el menú de aplicaciones o ejecutá
`openmobile-suite`.

### Paquete `.rpm` (Fedora / openSUSE)

```bash
sudo rpm -i dist/openmobile-suite-0.1.0-1.noarch.rpm
```

Luego ejecutá `openmobile-suite`.

### Arch Linux (PKGBUILD)

```bash
makepkg -si packaging/arch/PKGBUILD
```

Luego ejecutá `openmobile-suite`.

### AppImage (portable, cualquier Linux)

```bash
chmod +x dist/OpenMobileSuite-0.1.0-x86_64.AppImage
./dist/OpenMobileSuite-0.1.0-x86_64.AppImage
```

### Windows 10/11

Descirá `dist/OpenMobileSuite-0.1.0-windows-x64.zip` (generado en CI),
descomprimilo y ejecutá `openmobile-suite.exe`. El instalador opcional NSIS
/ Inno Setup puede generarse a partir del mismo paquete. El ejecutable
incluye Python 3.13 y PySide6 6.12, por lo que no hace falta instalar nada
en el sistema. **Windows 7/8 no son soportados** — ver
`docs/WINDOWS_LEGACY.md`.

### Desde el código fuente

```bash
git clone <URL-DEL-REPOSITORIO> openmobile-suite
cd openmobile-suite

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m openmobile
```

Para desarrollo y pruebas:

```bash
pip install -r requirements-dev.txt
```

Ver [docs/INSTALACION.md](docs/INSTALACION.md) para el detalle paso a paso.

## Uso rápido

Al iniciar, la barra lateral muestra las 11 secciones. Sin dispositivos
conectados la aplicación funciona igual y muestra estados vacíos reales; al
conectar un Android por USB las vistas de Dispositivos, Firmware y Laboratorio
se actualizan automáticamente.

Variables de entorno útiles:

- `OPENMOBILE_DATA_ROOT`: directorio del volumen de archivos (por defecto
  `/mnt/datos/openmobile-suite`). Si no existe o no es escribible, se activa el
  **modo limitado**.
- `OPENMOBILE_LOCAL_SHARE`: directorio local para DB/caché (por defecto
  `~/.local/share/openmobile-suite`).
- `OPENMOBILE_PLUGINS_DIR`: directorio de plugins de usuario (por defecto
  `${XDG_DATA_HOME:-~/.local/share}/openmobile-suite/plugins`).

## Desarrollo y pruebas

```bash
ruff check .
mypy openmobile
pytest -q
bash scripts/demo.sh          # demo reproducible sin hardware ni DB real
bash scripts/build_deb.sh     # construye dist/openmobile-suite_0.1.0_all.deb
python scripts/bench_perf.py  # benchmark de arranque y memoria
```

Los tests usan `QT_QPA_PLATFORM=offscreen` y bases de datos temporales; nunca
tocan `~/.local/share/openmobile-suite`. Las pruebas con dispositivo real están
marcadas con `@pytest.mark.integration` y se saltan si no hay hardware.

## Estructura del proyecto

```text
openmobile/
  core/        modelos, secciones, storage, contratos de plugins
  adapters/    ADB, Fastboot, SQLite, USB, archivos y ejecución de comandos
  services/    lógica de negocio, auditoría y detección de dispositivos
  ui/          vistas PySide6 y tema visual
  plugins/     plugins de fabricante integrados
  reports/     generación de informes
debian/        metadatos del paquete .deb
docs/          documentación técnica y guías
scripts/       migraciones SQL, demo, benchmark y build .deb
tests/         pruebas unitarias, de UI e integración
```

## Documentación

- [Instalación](docs/INSTALACION.md)
- [Arquitectura](docs/ARQUITECTURA.md)
- [Interfaz de usuario](docs/UI.md)
- [Almacenamiento híbrido](docs/ALMACENAMIENTO.md)
- [Esquema de base de datos](docs/ESQUEMA.md)
- [Plugins de usuario](docs/PLUGINS.md)
- [Dependencias y licencias](docs/DEPENDENCIAS.md)
- [Empaquetado `.deb`](docs/EMPAQUETADO.md)
- [Soporte de plataformas](docs/PLATAFORMAS.md)
- [Windows 7/8 y puerto legado](docs/WINDOWS_LEGACY.md)
- [Demo reproducible](docs/DEMO.md)
- [Rendimiento](docs/RENDIMIENTO.md)
- [Plan del proyecto](PLAN.md)
- [Historial de cambios](CHANGELOG.md)

## Seguridad y alcance

- La aplicación no requiere root ni usa servicios de red propios; no envía
  telemetría.
- No descarga firmware, no restaura ni flashea iPhones y no simula hardware.
- No saltea FRP, iCloud/Activation Lock, bloqueos de cuenta ni verificación de
  firma: solo ofrece diagnóstico y guía oficial para esos bloqueos.
- Los plugins de usuario son código Python ejecutado en el proceso de la
  aplicación. Instalá únicamente plugins de fuentes confiables. Ver
  [SECURITY.md](SECURITY.md).
- El desbloqueo de bootloader y el flasheo pueden borrar datos y afectar la
  garantía; verificá siempre el firmware y el modelo destino.

## Contribuir

Las contribuciones son bienvenidas. Leé [CONTRIBUTING.md](CONTRIBUTING.md) y el
[Código de Conducta](CODE_OF_CONDUCT.md). Para reportes sensibles, ver
[SECURITY.md](SECURITY.md).

## Licencia

OpenMobile Suite se distribuye bajo **GNU General Public License v3.0 only**
(`GPL-3.0-only`). Ver [LICENSE](LICENSE) y `debian/copyright`.
