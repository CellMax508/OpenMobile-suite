# Contribuir a OpenMobile Suite

Gracias por tu interés en mejorar OpenMobile Suite. Este proyecto es software
libre bajo GPL-3.0-only y acepta contribuciones mediante issues y pull requests.

## Código de conducta

Al participar, aceptás cumplir el [Código de Conducta](CODE_OF_CONDUCT.md).

## Configuración del entorno

Requisitos: Debian 13 (o compatible), Python 3.13 y, opcionalmente, `adb`,
`fastboot` y `pyudev` del sistema para probar con dispositivos reales.

```bash
git clone <URL-DEL-REPOSITORIO>
cd openmobile-suite
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

Ejecutar la aplicación:

```bash
python -m openmobile
```

## Comprobaciones antes de enviar un PR

```bash
ruff check .
mypy openmobile
pytest -q
bash scripts/demo.sh
bash scripts/build_deb.sh
```

Todas deben terminar sin errores. Los tests usan `QT_QPA_PLATFORM=offscreen` y
bases de datos temporales; nunca deben tocar `~/.local/share/openmobile-suite`.

Los paquetes `.rpm`, Arch (PKGBUILD), AppImage y Windows quedan pendientes de
CI en este entorno (no hay `rpmbuild`, `appimagetool` ni runner de Windows
localmente) — se validan en GitHub Actions (ver `.github/workflows/ci.yml`).

## Reglas de desarrollo

- **Sin hardware simulado:** no inventar dispositivos, salidas de `adb`/`fastboot`
  ni datos de firmware. En tests unitarios se permiten dobles inyectados
  (`FakeCommandRunner`, adaptadores falsos) con salidas fijas; la aplicación
  real siempre usa herramientas y datos reales.
- **Sin `sudo`, Electron, QtWebEngine ni Docker** en la aplicación.
- **SQLite no guarda BLOBs:** las imágenes, PDFs, Gerber, adjuntos y
  exportaciones van al almacenamiento de archivos (HDD) y la base solo guarda
  rutas relativas y hashes.
- **Comandos externos:** usar listas de argumentos con timeout y sin
  `shell=True` (ver `openmobile/adapters/commands.py`).
- **Estilo:** `ruff` (línea 100, reglas E/F/I/B) y `mypy` con
  `disallow_untyped_defs = true`.
- **Documentación:** actualizar `README.md`, `docs/` y `CHANGELOG.md` cuando
  corresponda. Mantener el idioma español en la documentación y la interfaz.
- **Migraciones:** no modificar `scripts/migrate_*.sql` ya publicadas; agregar
  una nueva y actualizar `SCHEMA_VERSION` en
  `openmobile/adapters/sqlite_adapter.py`.
- **Plugins:** los plugins de fabricante integrados van en
  `openmobile/plugins/<id>.py` y exponen `PLUGIN = <Clase>()`. Los plugins de
  usuario se documentan en `docs/PLUGINS.md`.

## Estructura

| Carpeta | Responsabilidad |
|---|---|
| `openmobile/core/` | Modelos, secciones, almacenamiento, plugins base |
| `openmobile/adapters/` | ADB, Fastboot, SQLite, USB, archivos y comandos |
| `openmobile/services/` | Lógica de negocio y auditoría |
| `openmobile/ui/` | Vistas PySide6 y tema |
| `openmobile/plugins/` | Plugins de fabricante integrados |
| `scripts/` | Migraciones SQL, demo, benchmark y build scripts (`.deb`, `.rpm`, AppImage, todos) |
| `tests/` | Pruebas unitarias, de UI y de integración opcional |
| `debian/` | Metadatos del paquete `.deb` |
| `packaging/rpm/` | Spec y metadatos del paquete `.rpm` |
| `packaging/arch/` | PKGBUILD de Arch Linux |
| `packaging/windows/` | Spec de PyInstaller, `.ico` e ícono para Windows |
| `.github/workflows/ci.yml` | CI: tests, `.deb`, `.rpm`, Arch, AppImage y Windows |

## Commits y pull requests

- Usar mensajes descriptivos en español (o inglés claro) que expliquen el
  "qué" y el "por qué".
- Un PR por cambio lógico; incluir tests para funcionalidad nueva o corregida.
- Completar la plantilla de pull request y verificar que la CI esté en verde.
- No subir credenciales, bases de datos locales, `.venv`, `dist/` ni archivos
  personales.

## Reportar problemas

- Errores de funcionamiento: usar la plantilla de issue e incluir pasos para
  reproducir, versión de Python/PySide6, salida de `adb`/`fastboot` si aplica y
  logs sin datos personales.
- Vulnerabilidades: seguir [SECURITY.md](SECURITY.md), no abrir un issue
  público con detalles explotables.

## Licencia

Al contribuir aceptás que tus aportes se licencien bajo GPL-3.0-only, la misma
licencia del proyecto (ver `LICENSE`).
