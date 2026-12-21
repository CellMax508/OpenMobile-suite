# Guía de Instalación - OpenMobile Suite

Esta guía detalla cómo instalar y ejecutar OpenMobile Suite en Debian 13 (Trixie)
y otras distribuciones soportadas.

## Paquetes disponibles

| Formato | Plataforma | Script / Generador |
|---|---|---|
| `.deb` | Debian 13 / Ubuntu | `scripts/build_deb.sh` |
| `.rpm` | Fedora / openSUSE | `scripts/build_rpm.sh` + `packaging/rpm/openmobile-suite.spec` |
| Arch (PKGBUILD) | Arch Linux | `packaging/arch/PKGBUILD` |
| AppImage | Cualquier Linux x86_64 | `scripts/build_appimage.sh` |
| ZIP / ejecutable | Windows 10/11 | `scripts/build_windows.ps1` + `packaging/windows/openmobile-suite.spec` |

## Requisitos del Sistema
- **SO:** Debian 13 "Trixie" (o compatible), Fedora, openSUSE, Arch Linux o
  Windows 10/11.
- **Python:** 3.13+ (en Windows el ejecutable de PyInstaller ya lo incluye).
- **Arquitectura:** amd64 / all (Linux); x86_64 (Windows, AppImage).

## Opción 1: Instalación vía Paquete .deb (Recomendado)

Si tienes el archivo `.deb` (generado en `dist/`):

```bash
# Instalar dependencias necesarias
sudo apt update
sudo apt install python3-pyside6.qtwidgets python3-pyside6.qtgui \
                 python3-pyside6.qtpdf python3-pyudev adb fastboot

# Instalar el paquete
sudo dpkg -i openmobile-suite_0.2.0_all.deb
# En caso de faltar dependencias después del dpkg:
sudo apt install -f
```

La aplicación aparecerá en el menú de aplicaciones bajo la categoría "Utilidades".

### Opción 1.b: Paquete `.rpm` (Fedora / openSUSE)

```bash
# Construir el .rpm
bash scripts/build_rpm.sh

# Instalar
sudo rpm -i dist/openmobile-suite-0.2.0-1.noarch.rpm
```

El script requiere `rpmbuild` (paquete `rpm` en Debian/Ubuntu). En CI
(ubuntu-latest) se instala con `sudo apt-get install -y rpm`.

### Opción 1.c: Arch Linux (PKGBUILD)

```bash
makepkg -si packaging/arch/PKGBUILD
```

La validación estática se hace con `namcap packaging/arch/PKGBUILD` (en CI
dentro de un contenedor Arch Linux).

### Opción 1.d: AppImage (portable, cualquier Linux x86_64)

```bash
bash scripts/build_appimage.sh
chmod +x dist/OpenMobileSuite-0.2.0-x86_64.AppImage
./dist/OpenMobileSuite-0.2.0-x86_64.AppImage
```

Requiere `pyinstaller` (`pip install pyinstaller`) y `appimagetool` (se
descarga automáticamente en CI), además de `squashfs-tools`,
`desktop-file-utils` y `xz-utils`. El AppImage incluye Python 3.13 y PySide6
6.12 (bundle de PyInstaller), por lo que es portable entre distribuciones.

### Opción 1.e: Windows 10/11

En una máquina Windows (CI: `windows-latest`):

```powershell
pwsh scripts/build_windows.ps1
```

Esto genera el ejecutable PyInstaller, ejecuta los smoke tests
`--version` y `--self-test`, y crea el ZIP portable en
`dist/OpenMobileSuite-0.2.0-windows-x64.zip`. Requiere Windows 10 o 11;
**Windows 7/8 no son soportados** (ver `docs/WINDOWS_LEGACY.md`).

## Opción 2: Instalación para Desarrollo (Venv)

Si deseas ejecutar desde el código fuente sin instalar en el sistema:

1. **Clonar el repositorio:**
   ```bash
   git clone <repo-url>
   cd openmobile-suite
   ```

2. **Crear y activar entorno virtual:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Instalar dependencias** (ver `docs/DEPENDENCIAS.md` y `requirements.txt`):
   ```bash
   pip install -r requirements.txt
   # Para desarrollo y pruebas:
   pip install -r requirements-dev.txt
   ```

4. **Ejecutar:**
   ```bash
   python -m openmobile
   ```

## Post-Instalación
Asegúrate de que tu usuario pertenezca al grupo `plugdev` para interactuar con dispositivos Android vía USB sin root:

```bash
sudo usermod -aG plugdev $USER
# Reiniciar sesión para aplicar cambios
```
