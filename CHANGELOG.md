# Changelog

Todos los cambios notables de OpenMobile Suite se documentan en este archivo.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/)
y el versionado sigue [Semantic Versioning](https://semver.org/lang/es/).

## [0.1.0] - 2026-12-20

### Agregado

- Aplicación de escritorio PySide6 (Qt 6.12) con 10 secciones: Inicio,
  Dispositivos, Diagnóstico, Firmware, Administrador de datos, Herramientas
  Android, Laboratorio multimarca, Electrónica, Servicio técnico y Configuración.
- Detección en tiempo real de dispositivos ADB, Fastboot y USB (pyudev), con
  historial de conexiones y auditoría en SQLite.
- Servicio técnico (CRM): clientes, equipos, órdenes de trabajo, ítems,
  repuestos e informes CSV/PDF.
- Visor de documentos electrónicos: PDF (QtPdf), imágenes y Gerber, con capas,
  marcadores persistentes y almacenamiento de archivos fuera de SQLite.
- Herramientas Android reales: shell ADB, captura de pantalla PNG
  (`adb exec-out screencap -p`), tap, swipe y teclas.
- Plugins de fabricante integrados: Motorola, Google Pixel, Samsung, Xiaomi,
  OnePlus, OPPO/realme, Sony, Nothing y Apple/iPhone (detección USB y guía
  informativa; la suite no flashea ni restaura iPhones).
- Plugins de usuario instalables desde Configuración (archivo `.py` o paquete)
  con directorio configurable, validación, aislamiento de errores y auditoría.
- Almacenamiento híbrido: DB SQLite y caché en NVMe; firmware, backups,
  adjuntos y exportaciones en HDD, con modo limitado si el volumen no está
  disponible.
- Paquete `.deb` nativo (`scripts/build_deb.sh`), lanzador, entrada `.desktop`
  e ícono SVG.
- Documentación completa en `docs/` y demo reproducible (`scripts/demo.sh`).
- Benchmark de rendimiento (`scripts/bench_perf.py`).
- Integración continua (ruff, mypy, pytest y construcción del `.deb`).

### Cambiado

- Tema oscuro con contraste alto y reglas para todos los controles nativos.
- Se eliminaron las referencias visibles a "etapa" en la interfaz.
- El Laboratorio multimarca actualiza la detección al conectar/desconectar
  dispositivos.

### Corregido

- Migraciones SQL incluidas en el `.deb` (`/opt/openmobile-suite/scripts`).
- Contraste de textos y fondos en widgets nativos (tema Fusion + QSS).
- Reporte PDF real en la demo reproducible.

### Seguridad

- Sin Electron, QtWebEngine, Docker ni ejecución como root.
- Comandos externos con listas de argumentos, timeout y sin `shell=True`.
- SQLite no almacena BLOBs ni datos inventados.
- Los plugins de usuario son código Python en proceso: instalar solo fuentes
  confiables (ver `SECURITY.md` y `docs/PLUGINS.md`).
