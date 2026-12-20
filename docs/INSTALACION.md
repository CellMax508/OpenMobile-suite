# Guía de Instalación - OpenMobile Suite

Esta guía detalla cómo instalar y ejecutar OpenMobile Suite en Debian 13 (Trixie).

## Requisitos del Sistema
- **SO:** Debian 13 "Trixie" (o compatible).
- **Python:** 3.13+.
- **Arquitectura:** amd64 / all.

## Opción 1: Instalación vía Paquete .deb (Recomendado)

Si tienes el archivo `.deb` (generado en `dist/`):

```bash
# Instalar dependencias necesarias
sudo apt update
sudo apt install python3-pyside6.qtwidgets python3-pyside6.qtgui \
                 python3-pyside6.qtpdf python3-pyudev adb fastboot

# Instalar el paquete
sudo dpkg -i openmobile-suite_0.1.0_all.deb
# En caso de faltar dependencias después del dpkg:
sudo apt install -f
```

La aplicación aparecerá en el menú de aplicaciones bajo la categoría "Utilidades".

## Opción 2: Instalación para Desarrollo (Venv)

Si deseas ejecutar desde el código fuente sin instalar en el sistema:

1. **Clonar el repositorio:**
   ```bash
   git clone <repo-url>
   cd openmobile-suite
   ```

2. **Crear y activar entorno virtual:**
   ```bash
   python3 -m venv --system-site-packages .venv
   source .venv/bin/activate
   ```

3. **Instalar dependencias** (ver `docs/DEPENDENCIAS.md`):
   ```bash
   pip install PySide6-Pdf==6.12.1.140 pyudev
   # Opcional para desarrollo y pruebas:
   pip install pytest pytest-qt ruff mypy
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
