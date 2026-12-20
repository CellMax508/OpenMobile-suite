# Guía de Empaquetado - OpenMobile Suite

Este documento describe el proceso de generación de los paquetes nativos de
OpenMobile Suite para las distintas plataformas soportadas.

## Filosofía de Empaquetado
- **Sin Root:** Los scripts de construcción no requieren `sudo` (usa `fakeroot`
  internamente para el `.deb`).
- **Aislamiento:** La aplicación se instala en `/opt/openmobile-suite` (Linux)
  o en un directorio autopuerto (Windows/AppImage).
- **Lanzador Dinámico:** Se instala un script en `/usr/bin/openmobile-suite`
  que inyecta el `PYTHONPATH` necesario para usar las librerías del sistema.
- **Licencia:** Todos los paquetes incluyen `LICENSE` y avisos
  **GPL-3.0-only**. No hay dependencias privativas ni telemetría.
- **Sin Electron, QtWebEngine, Docker ni ejecución como root** en runtime.

## Formatos soportados

| Formato | Plataforma | Genera | Valida |
|---|---|---|---|
| `.deb` | Debian 13 / Ubuntu | `scripts/build_deb.sh` | `dpkg-deb -I / -c` |
| `.rpm` | Fedora / openSUSE | `scripts/build_rpm.sh` + `packaging/rpm/openmobile-suite.spec` | `rpm -qpl` |
| Arch (PKGBUILD) | Arch Linux | `packaging/arch/PKGBUILD` | `namcap` |
| AppImage | Cualquier Linux x86_64 | `scripts/build_appimage.sh` | ejecución directa |
| ZIP / ejecutable | Windows 10/11 | `scripts/build_windows.ps1` + `packaging/windows/openmobile-suite.spec` | `--version`, `--self-test` |

## Construir todos los paquetes Linux

```bash
chmod +x scripts/build_all_linux.sh
./scripts/build_all_linux.sh
```

El script orquesta `build_deb.sh`, `build_rpm.sh` y `build_appimage.sh`;
cada uno continúa independientemente si otro falla. Los artefactos quedan
en `dist/`.

## Estructura del Paquete `.deb`
El paquete sigue el estándar de Debian:
- `/opt/openmobile-suite/`: Código fuente, `scripts/migrate_*.sql` (las migraciones SQL que el adaptador busca en `<code_dir>/scripts`) y licencia.
- `/usr/bin/openmobile-suite`: Ejecutable de entrada.
- `/usr/share/applications/`: Archivo `.desktop` para integración con el escritorio.
- `/usr/share/icons/`: Icono de la aplicación en formato SVG.
- `/usr/share/doc/openmobile-suite/`: Documentación y licencia.

## Instrucciones de Construcción (`.deb`)

Para generar el paquete:

```bash
# Otorgar permisos de ejecución al script
chmod +x scripts/build_deb.sh

# Ejecutar el script
./scripts/build_deb.sh
```

El resultado se encontrará en `dist/openmobile-suite_0.1.0_all.deb`.

## Construcción de `.rpm` (Fedora / openSUSE)

```bash
chmod +x scripts/build_rpm.sh
./scripts/build_rpm.sh
```

Requiere `rpmbuild`. El resultado se encuentra en
`dist/openmobile-suite-0.1.0-1.noarch.rpm`.

El spec vive en `packaging/rpm/openmobile-suite.spec` y declara la licencia
`GPL-3.0-only`, `BuildArch: noarch`, `Requires python3 >= 3.13`, los paquetes
de PySide6 6.12, `pyudev` y `Recommends` de `adb`/`fastboot`.

## Construcción de Arch Linux (PKGBUILD)

```bash
makepkg -si packaging/arch/PKGBUILD
```

El PKGBUILD vive en `packaging/arch/PKGBUILD`, declara `license=('GPL-3.0-only')`,
`depends` de `python`, `pyside6` y `python-pyudev` (`android-tools` opcional),
e instala en `/opt/openmobile-suite`.

Validación estática (en CI se ejecuta dentro de un contenedor Arch Linux
`archlinux:base-devel`):

```bash
namcap packaging/arch/PKGBUILD
```

## Construcción de AppImage (portable, cualquier Linux x86_64)

```bash
chmod +x scripts/build_appimage.sh
./scripts/build_appimage.sh
```

Requiere `pyinstaller` (`pip install pyinstaller`) y `appimagetool` (se
descarga automáticamente en CI desde GitHub releases), además de
`squashfs-tools`, `desktop-file-utils` y `xz-utils`. El script construye un
bundle de PyInstaller con Python 3.13 + PySide6 6.12 + QtPdf y lo empaqueta
en el AppImage, por lo que no necesita Python ni dependencias externas en el
sistema destino. El resultado se encuentra en
`dist/OpenMobileSuite-0.1.0-x86_64.AppImage`. En CI se ejecuta además
`--self-test` sobre el AppImage generado.

## Construcción de Windows 10/11

En una máquina Windows (CI: `windows-latest`):

```powershell
pwsh scripts/build_windows.ps1
```

Esto genera el ejecutable PyInstaller (`packaging/windows/openmobile-suite.spec`),
ejecuta los smoke tests `--version` y `--self-test`, y crea el ZIP portable
en `dist/OpenMobileSuite-0.1.0-windows-x64.zip`. Requiere Windows 10 o 11;
**Windows 7/8 no son soportados** (ver `docs/WINDOWS_LEGACY.md`).

El `.exe` incluye Python 3.13 y PySide6 6.12, por lo que no hace falta
instalar nada en el sistema del usuario final.

## Verificación del Paquete
Para inspeccionar el contenido del paquete generado:

```bash
# Ver información del control (.deb)
dpkg-deb -I dist/openmobile-suite_0.1.0_all.deb

# Listar archivos contenidos (.deb)
dpkg-deb -c dist/openmobile-suite_0.1.0_all.deb

# Validar sin instalar: extraer y arrancar el código empaquetado
TMPDIR_DEMO="${TMPDIR:-/tmp}/openmobile-suite-debroot"
rm -rf "$TMPDIR_DEMO" && dpkg-deb -x dist/openmobile-suite_0.1.0_all.deb "$TMPDIR_DEMO"
bash scripts/run_installed.sh "$TMPDIR_DEMO" "$PWD/.venv/bin/python"
```

## Dependencias de Construcción (`.deb`)
- `dpkg-deb`: Herramienta estándar de Debian.
- `fakeroot`: Para simular permisos de root durante la creación del archivo.
- En Debian/Ubuntu se instalan con `sudo apt install fakeroot dpkg-dev`.
- `tar`, `gzip`: Para la compresión de datos.

## Notas sobre Windows 7/8
Python 3.13 + PySide6 6.12 + QtPdf no soportan Windows 7 ni 8. Esta versión
de OpenMobile Suite **no afirma soporte** para esos sistemas. Ver
`docs/WINDOWS_LEGACY.md` para el plan de puerto legado independiente.
