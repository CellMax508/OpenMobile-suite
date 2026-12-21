# Changelog

Todos los cambios notables de OpenMobile Suite se documentan en este archivo.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/)
y el versionado sigue [Semantic Versioning](https://semver.org/lang/es/).

## [0.2.0] - 2026-12-21

### Agregado

- Sección **Recuperación** (etapa 10): diagnóstico de dispositivos Android e
  iPhone por VID/PID y modo (ADB, fastboot, EDL, download, DFU/Recovery).
- Matriz de capacidades honesta por fabricante con estados `definido`,
  `requiere_herramienta_externa` y `solo_guia`; nada se marca como verificado
  sin hardware real.
- Backends de recuperación: ADB, fastboot, Qualcomm EDL (`qdl`), Samsung
  download (`heimdall`) e iOS solo guía oficial. MediaTek, Unisoc y LG quedan
  como guía.
- Confirmación destructiva exacta `CONFIRMAR RECUPERACION <serial>`,
  validación de archivos y SHA-256 antes de ejecutar y auditoría en SQLite.
- Detección de FRP solo diagnóstica, con guía por la vía oficial (cuenta de
  Google, servicio técnico o MDM); no se elude ningún bloqueo.
- `docs/RECUPERACION.md` con alcance, matriz, FRP, iOS y limitaciones.
- 27 pruebas nuevas del módulo de recuperación.

### Cambiado

- La aplicación pasa de 10 a 11 secciones y el README refleja el nuevo módulo.
- Versión del proyecto y de todos los empaquetados a `0.2.0`.

### Corregido

- Eliminado un borrado ADB inválido: el wipe se realiza con `fastboot -w`.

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
- Empaquetado multiplataforma: `.rpm` (`scripts/build_rpm.sh` +
  `packaging/rpm/openmobile-suite.spec`), Arch Linux (PKGBUILD),
  AppImage portable (`scripts/build_appimage.sh`) y Windows 10/11
  (PyInstaller, `scripts/build_windows.ps1` +
  `packaging/windows/openmobile-suite.spec`).
- `scripts/build_all_linux.sh` para orquestar `.deb`, `.rpm` y AppImage.
- Documentación completa en `docs/` y demo reproducible (`scripts/demo.sh`).
- Benchmark de rendimiento (`scripts/bench_perf.py`).
- Integración continua (ruff, mypy, pytest, `.deb`, `.rpm`, Arch, AppImage y
  Windows).
- `docs/PLATAFORMAS.md`: matriz de soporte de plataformas y empaquetado.
- `docs/WINDOWS_LEGACY.md`: plan de puerto legado para Windows 7/8
  (rama/versión independiente; no se declara soporte en esta versión).
- Abstracción multiplataforma: `openmobile/core/platform_support.py` y
  `openmobile/adapters/usb_interface.py`; backend USB nativo de Windows
  (SetupAPI/CfgMgr32 vía ctypes, sin importar pyudev) y pyudev en Linux.
- Detección de versión de Windows al inicio: si < Windows 10, mensaje claro y
  salida limpia sin tracebacks.
- Flags CLI `--version` e `--self-test` para smoke tests de empaquetado.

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
