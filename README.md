# OpenMobile Suite

Suite de diagnóstico, gestión de firmware, backup de datos y servicio técnico
para dispositivos móviles Android. Escritura en Python 3.13 con PySide6 (Qt 6)
y SQLite. Ejecuta como usuario normal sobre Debian 13.

> **Estado:** ETAPA 1 completada (arquitectura, esquema SQLite y esqueleto que
> arranca con ventana vacía y `StorageManager`). Sin módulos funcionales aún.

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

Debe abrirse una ventana vacía con un banner inferior indicando el estado del
almacenamiento (modo normal o modo limitado si el HDD no está disponible).

## 3. Estructura del repositorio

```
openmobile-suite/
├── PROMPT.md
├── PLAN.md
├── README.md
├── LICENSE (GPL-3.0)
├── pyproject.toml
├── debian/
├── docs/
│   ├── ARQUITECTURA.md
│   ├── ALMACENAMIENTO.md
│   └── ESQUEMA.md
├── openmobile/
│   ├── __main__.py
│   ├── app.py
│   ├── core/
│   │   └── storage.py
│   ├── services/
│   ├── adapters/
│   │   └── sqlite_adapter.py
│   ├── plugins/
│   └── ui/
│       └── main_window.py
├── scripts/
│   └── migrate_001_initial.sql
├── tests/
└── scripts/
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
