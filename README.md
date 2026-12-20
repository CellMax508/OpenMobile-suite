# OpenMobile Suite

Suite de diagnóstico, gestión de firmware, backup de datos y servicio técnico
para dispositivos móviles Android. Escrita en Python 3.13 con PySide6 (Qt 6)
y SQLite. Ejecuta como usuario normal sobre Debian 13.

> **Estado:** PROYECTO FINALIZADO (ETAPAS 1-10 completadas).
> Incluye empaquetado nativo .deb, pruebas integrales, benchmarking de rendimiento
> y documentación completa.

## 1. Documentación

- **Guía de Instalación:** [docs/INSTALACION.md](docs/INSTALACION.md)
- **Guía de Empaquetado:** [docs/EMPAQUETADO.md](docs/EMPAQUETADO.md)
- **Reporte de Rendimiento:** [docs/RENDIMIENTO.md](docs/RENDIMIENTO.md)
- **Arquitectura y Diseño:** [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md)
- **Guía de Plugins de Usuario:** [docs/PLUGINS.md](docs/PLUGINS.md)
- **Almacenamiento Híbrido:** [docs/ALMACENAMIENTO.md](docs/ALMACENAMIENTO.md)
- **Esquema de Base de Datos:** [docs/ESQUEMA.md](docs/ESQUEMA.md)
- **Guía de Demo Reproducible:** [docs/DEMO.md](docs/DEMO.md)

## 2. Instalación Rápida (Debian 13)

Si tienes el paquete `.deb`:

```bash
sudo apt install ./dist/openmobile-suite_0.1.0_all.deb
```

Si prefieres desarrollo:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m openmobile
```

## 3. Características Principales

1.  **Inicio:** Estado del sistema, plugins y auditoría.
2.  **Dispositivos:** Detección en tiempo real (ADB, Fastboot, USB).
3.  **Diagnóstico:** Tests de hardware y logs de sistema.
4.  **Firmware:** Catálogo y flasheo (soporta Motorola, Pixel, Samsung, Xiaomi, OnePlus, OPPO, Sony, Nothing y Apple/iPhone — detección USB y guía informativa; la suite no flashea ni restaura iPhones).
5.  **Administrador de Datos:** Backups y restauración.
6.  **Herramientas Android:** Shell ADB, captura de pantalla y control de entrada (tap, swipe, teclas).
7.  **Laboratorio Multimarca:** Scripts específicos por fabricante.
8.  **Electrónica:** Visor de esquemáticos (Gerber, PDF, Imágenes).
9.  **Servicio Técnico:** CRM completo (Clientes, Equipos, Órdenes de Trabajo).
10. **Configuración:** Ajustes de rutas, temas y plugins.

## 4. Rendimiento (Objetivos Cumplidos)

- **Arranque:** < 3.0s (Actual: ~0.5s)
- **Memoria:** < 300MB (Actual: ~55MB)
- **Sin Electron ni QtWebEngine:** Basado íntegramente en widgets nativos y QtPdf.

## 5. Pruebas y Calidad

```bash
ruff check openmobile
mypy openmobile
pytest
./scripts/demo.sh  # Ejecuta una demo funcional completa
```

