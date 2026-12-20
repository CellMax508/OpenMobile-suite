# OpenMobile Suite

Suite de diagnóstico, gestión de firmware, backup de datos y servicio técnico
para dispositivos móviles Android. Escritura en Python 3.13 con PySide6 (Qt 6)
y SQLite. Ejecuta como usuario normal sobre Debian 13.

> **Estado:** ETAPA 9 completada (servicio técnico: clientes, equipos, órdenes de
> trabajo, repuestos e informes PDF/CSV; módulos funcionales etapas 3–9
> implementados). ETAPA 10 pendiente (.deb, docs final, rendimiento).

## 1. Requisitos

- Debian 13 (o derivado) x86_64.
- Python 3.13.
- PySide6 6.x (paquete del sistema: `libpyside6-py3-6.8`, `python3-pyside6.qtcore`, etc.).
- `adb` y `fastboot` del sistema (etapas futuras; no requeridos en la ETAPA 1).
- SQLite 3 con FTS5 y WAL.

## 2. Instalación reproducible en Debian 13

### A. Con paquetes del sistema (recomendado)

```bash
# 1. Crear directorio del proyecto en NVMe
mkdir -p ~/proyectos
cd ~/proyectos

# 2. Clonar / copiar este repositorio
git clone <url-del-repositorio> openmobile-suite
cd openmobile-suite

# 3. Instalar dependencias del sistema
sudo apt-get install -y \
  python3-pyside6.qtcore python3-pyside6.qtwidgets \
  python3-pyside6.qtsvg python3-pyside6.qtxml \
  android-sdk-platform-tools-common sqlite3

# 4. Entorno virtual con --system-site-packages (para no duplicar Qt)
python3 -m venv --system-site-packages .venv
source .venv/bin/activate

# 5. Instalar dependencias de desarrollo
pip install pytest pytest-qt ruff mypy
```

### B. Verificar que arranca

```bash
source .venv/bin/activate
python -m openmobile
```

Debe abrirse la ventana principal con la sidebar de 10 secciones, la pantalla de
Inicio y un banner inferior con el estado del almacenamiento (modo normal o modo
limitado si el HDD no está disponible).

### C. Secciones de la interfaz (ETAPA 2)

1. Inicio.
2. Dispositivos.
3. Diagnóstico.
4. Firmware.
5. Administrador de datos.
6. Herramientas Android.
7. Laboratorio multimarca.
8. Electrónica.
9. Servicio técnico.
10. Configuración.

Inicio muestra el estado real (sin dispositivo conectado en la ETAPA 2), los
plugins cargados y las últimas operaciones de `audit_log`. Las secciones aún no
implementadas informan su etapa y no muestran datos simulados.

Los plugins de fabricante se descubren desde `openmobile/plugins/`: cada módulo
que exponga un atributo `PLUGIN` con una instancia de `VendorPlugin` se carga al
arrancar. Ver `docs/UI.md`.

## 3. Estructura del repositorio

```
openmobile-suite/
├── PLAN.md
├── README.md
├── LICENSE
├── pyproject.toml
├── debian/
├── docs/
│   ├── ARQUITECTURA.md
│   ├── ALMACENAMIENTO.md
│   ├── ESQUEMA.md
│   └── UI.md
├── openmobile/
│   ├── __main__.py
│   ├── app.py
│   ├── core/
│   │   ├── audit.py
│   │   ├── plugin.py
│   │   ├── sections.py
│   │   └── storage.py
│   ├── services/
│   │   ├── audit_service.py
│   │   ├── home_service.py
│   │   ├── device_service.py
│   │   ├── service_center_service.py
│   │   ├── data_service.py
│   │   └── electronics_service.py
│   ├── adapters/
│   │   └── sqlite_adapter.py
│   ├── plugins/
│   │   └── manager.py
│   └── ui/
│       ├── main_window.py
│       ├── theme.py
│       ├── views.py
│       ├── service_center_view.py
│       ├── firmware_view.py
│       ├── reports_view.py
│       ├── data_admin_view.py
│       ├── electronics_view.py
│       ├── electronics_canvas.py
│       └── vendor_lab_view.py
├── scripts/
│   ├── migrate_001_initial.sql
│   ├── migrate_002_devices.sql
│   ├── migrate_003_firmware.sql
│   ├── migrate_004_backups.sql
│   ├── migrate_005_backup_type.sql
│   ├── migrate_006_electronics.sql
│   └── migrate_007_service_center.sql
└── tests/
    ├── conftest.py
    ├── test_db.py
    ├── test_plugins.py
    ├── test_storage.py
    ├── test_ui.py
    └── test_service_center.py
```

## 4. Almacenamiento

Ver `docs/ALMACENAMIENTO.md`. Resumen:

| Contenido | Ubicación |
|-----------|-----------|
| Código, venv, `.git` | `~/proyectos/openmobile-suite` (NVMe) |
| SQLite, WAL, logs, caché | `~/.local/share/openmobile-suite/` (NVMe) |
| Configuración | `~/.config/openmobile-suite/` |
| Firmware, backups, adjuntos | `/mnt/datos/openmobile-suite/` (HDD) |
| Staging de flasheo | `~/.cache/openmobile-suite/staging/` (NVMe) |

El data root (HDD) se verifica al arranque. Si no está disponible, la app entra
en **modo limitado** con banner visible y nunca crea directorios bajo `/`.

## 5. Pruebas y calidad

```bash
source .venv/bin/activate
ruff check openmobile tests
mypy openmobile
pytest
```

## 6. Licencia

GPL-3.0-only. Véase `LICENSE`.
