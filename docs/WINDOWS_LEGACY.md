# Puerto legacy para Windows 7 / 8 / 8.1 — plan separado

> Este documento describe un **puerto independiente** de OpenMobile Suite para Windows 7, 8 y 8.1.
> **No forma parte de la versión actual (0.1.0).** La versión actual **no soporta** Windows < 10
> y sale con un mensaje claro al iniciarse en esos sistemas (ver `unsupported_windows_message()` en
> `openmobile/core/platform_support.py`).

## Por qué no se soporta en esta versión

- **Python 3.13** deja de soportar Windows 7 y 8 (soporte oficial desde Windows 10).
- **PySide6 6.12 / Qt 6.12** requiere Windows 10 como mínimo.
- **QtPdf** no está disponible para Windows 7/8.
- No se debe forzar la app actual en esos sistemas ni simular compatibilidad.

## Alcance del puerto legacy (rama/versión independiente)

| Ítem | Versión actual (0.1.0) | Puerto legacy (plan) |
|---|---|---|
| Rama | `main` (GPL-3.0-only) | Rama separada, p. ej. `legacy-win78` |
| Versión | 0.1.0 | 0.1.0-legacy (o 0.2.0-legacy) |
| Python | 3.13 | 3.8 / 3.9 (últimos con soporte Win7/8) |
| Qt / PySide | PySide6 6.12 (Qt 6.12) | PySide2 / Qt 5.15 LTS |
| QtPdf | Sí | No (reemplazo: visor PDF alternativo o sin visor) |
| Backend USB Windows | SetupAPI/CfgMgr32 (ctypes) | SetupAPI/CfgMgr32 (ctypes) o pywinusb |
| PyInstaller | Sí (Python 3.13) | Sí, compatible con Win7/8 |
| Empaquetado | ZIP + NSIS/Inno opcional | ZIP + instalador Inno Setup (compatible Win7) |
| Pruebas | CI automatizado | Solo válidas en máquinas reales / CI legacy |
| Reclamación de soporte | Win 10 1809+ / Win 11 | Win 7 SP1, 8, 8.1 |

## Trabajo pendiente para el puerto legacy

1. **Crear rama independiente** (no mezclar con `main`):
   ```bash
   git checkout -b legacy-win78
   ```

2. **Retroceder dependencias:**
   - Python 3.8 o 3.9 (últimos que instalan en Windows 7 con parches).
   - PySide2 (Qt 5.15 LTS) en lugar de PySide6 6.12.
   - Eliminar QtPdf; usar visor alternativo o quitar la sección Electrónica de PDF.

3. **Adaptar código:**
   - Reemplazar imports de PySide6 por PySide2.
   - Revisar APIs de Qt que cambiaron entre Qt 5 y Qt 6.
   - Mantener el backend USB vía ctypes (SetupAPI/CfgMgr32) que funciona en Win7/8.
   - Ajustar rutas de Windows (%APPDATA%, %LOCALAPPDATA%) igual que en la versión actual.

4. **Empaquetado:**
   - PyInstaller compatible con Python 3.8/3.9 y Windows 7.
   - Instalador Inno Setup (soporta Win7) en lugar de NSIS si fuera necesario.
   - ZIP portable: `OpenMobileSuite-legacy-<version>-windows-x86.zip`.

5. **Pruebas:**
   - Solo ejecutables en máquinas reales con Windows 7/8/8.1 o CI legacy dedicado.
   - No se ejecutan en runners estándar de GitHub (windows-latest es Windows 10/11).

6. **Documentación:**
   - No reclamar soporte Win7/8 en la versión actual.
   - Este documento (WINDOWS_LEGACY.md) es el plan; actualizarlo al iniciar el puerto.

## Nota

Este puerto es independiente y no afecta a la versión 0.1.0 ni a sus paquetes (.deb, .rpm, Arch, AppImage, Windows 10/11).
