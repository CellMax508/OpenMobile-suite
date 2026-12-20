# PLAN.md — OpenMobile Suite

> Hoja de ruta de las 10 etapas y criterios de aceptación. Se actualiza a
> medida que se completa cada etapa.

## Estado actual

- **Herramientas Android completada:** se reemplazó el placeholder de la sección `android_tools` por `AndroidToolsView` + `AndroidToolsService` reales: shell ADB (`adb shell`), captura de pantalla (`adb exec-out screencap -p` a `attachments/screenshots` con SHA-256 y auditoría), control de entrada (tap/swipe/teclado), selector de dispositivo y modo limitado con `LimitedWarning` y captura deshabilitada; `run_command_bytes` en `commands.py`, 14 tests nuevos (servicio + UI + wiring) y documentación actualizada.
- **Plugins de fabricante de usuario completada:** PluginManager centralizado (QObject) con discover(), install(), remove(), reload(); Template de plugin en docs/PLUGINS.md; Tarjeta de UI en SettingsView para install/remove/reload de plugins de usuario; Wiring de PluginManager compartido entre MainWindow -> Views -> HomeView y VendorLabView; Plugin de usuario en directorio: carga dinámica con importlib.util; validación de plugin_id, display_name, vendors, detect(), fuentes, particiones y avisos; aisla fallos, registro de auditoría; Modo limitado: carga y gestiona plugins de usuario cuando el HDD no está disponible; Plantilla de plugin .py (Ejemplo): lista y verificada como cargable; Pruebas QA completas (pytest-qt) para discovery, fallo, duplicado, install, remove, reload, template, modo limitado y UI. Sin cambios de esquema.
- **ETAPA 10 completada:** Finalización del proyecto — Paquete .deb nativo (scripts/build_deb.sh) construido sin root usando fakeroot, instalado en /opt/openmobile-suite con lanzador en /usr/bin; Empaquetado multiplataforma: .rpm (scripts/build_rpm.sh + packaging/rpm/openmobile-suite.spec), Arch PKGBUILD (packaging/arch/PKGBUILD), AppImage (scripts/build_appimage.sh) y Windows 10/11 PyInstaller (scripts/build_windows.ps1 + packaging/windows/openmobile-suite.spec); build_all_linux.sh para orquestar .deb/.rpm/AppImage; CI (ci.yml) con jobs de .deb, .rpm, Arch, AppImage y Windows; Documentación final exhaustiva (INSTALACION.md, EMPAQUETADO.md, RENDIMIENTO.md, README.md actualizado, docs/PLATAFORMAS.md, docs/WINDOWS_LEGACY.md); Demo funcional completa (scripts/demo.sh) que genera archivos reales (PDF/PNG/Gerber) y valida servicios; ruff/mypy limpios y pytest verde. PROYECTO FINALIZADO.
- **ETAPA 9 completada:** Servicio técnico — CRM de clientes, equipos, órdenes de trabajo, repuestos e informes PDF/CSV. Migración 007 (5 tablas: clients, equipment, work_orders, work_order_items, spare_parts), SCHEMA_VERSION=7, ServiceCenterService con CRUD completo, validaciones ValueError, total de orden como suma(quantity*unit_price), auditoría por mutación, informes HTML/CSV, ServiceCenterView con 4 pestañas, resaltado de bajo stock, modo limitado con LimitedWarning, tests nuevos con pytest-qt offscreen, ruff/mypy limpios y pytest verde.
- **ETAPA 8 completada:** Electrónica — visor PDF (QtPdf), imágenes y Gerber (RS-274X) con panel de capas (visibilidad y color por capa), zoom/pan/paginación, anotaciones por página (coordenadas 0..1) persistidas en SQLite con ON DELETE CASCADE, modo limitado con LimitedWarning, migración 006 (electronic_documents + electronic_annotations), tests nuevos (parser Gerber, UI con pytest-qt offscreen, servicio, migración), ruff/mypy limpios y pytest verde.
- **ETAPA 7 completada:** VendorPlugin con detección por getprop, plugins Pixel, Motorola, Samsung, Xiaomi, OnePlus, OPPO, Sony, Nothing y Apple/iPhone (9 plugins de fabricante), VendorLabView (key vendor_lab), modo limitado con LimitedWarning (la detección en memoria y las referencias de sólo lectura siguen habilitadas; sólo las acciones que escriben en el volumen quedan deshabilitadas), tests de descubrimiento, detección, metadatos, fuentes y notices, modo limitado/normal e integración real. Apple se detecta también por VID USB 05ac (sin comandos de hardware); la suite no flashea ni restaura iPhones.
- **ETAPA 6 completada:** Backups por app (APK y datos), explorador de archivos, APKs, restauración. Migración 005 (backup_type) y list_backups() con logging de errores.
- **ETAPA 5 completada:** Catálogo de firmware, verificación de checksums, staging en NVMe, y flashing guiado con confirmación tipada.
- **ETAPA 4 completada:** Technical diagnostic reports exportable to HTML/JSON/PDF.
- ETAPA 3 completada.
- ETAPA 2 completada.
- ETAPA 1 completada.

## Etapas

| # | Etapa | Objetivo | Criterios de aceptación | Estado |
|---|-------|----------|-------------------------|--------|
| 1 | Arquitectura | docs, PLAN.md, esquema SQLite, esqueleto con ventana vacía y StorageManager | docs escritas, `ruff`/`mypy` limpios, `pytest` verde, app arranca, `git commit` | completada |
| 2 | UI y modularidad | sidebar de 10 secciones, navegación, tema, pantalla Inicio con estado vacío, plugins cargables | sidebar renderiza, navegación funciona, pantalla Inicio muestra estado vacío real | completada |
| 3 | USB/ADB/Fastboot | detección, hotplug, identificación, logs; tests con salidas simuladas + integración real | detecta dispositivos, hotplug funciona, tests unitarios verdes, integración salta si no hay dispositivo | completada |
| 4 | Diagnóstico | informe técnico exportable (HTML/JSON/PDF) con secciones y fecha | informe generado, exportable a HTML/JSON/PDF | completada |
| 5 | Firmware | catálogo, checksums, staging NVMe, flashing guiado con confirmación tipada | checksum verificado antes de flashear, staging usado, confirmación requerida | completada |
| 6 | Datos | backups, explorador de archivos, APKs, restauración | backup por app, explorador vía adb shell, instalación/desinstalación de APK | completada |
| 7 | Multimarca | VendorPlugin + al menos Pixel y Motorola completos | interfaz definida, 9 plugins de fabricante implementados | completada |
| 8 | Electrónica | visor PDF (QtPdf), imágenes, Gerber, capas, zoom, marcadores, anotaciones en DB | visor funciona, anotaciones persistidas | completada |
| 9 | Servicio técnico | CRM completo: clientes, equipos, órdenes, repuestos, informes PDF/CSV | CRM operativo en SQLite NVMe | completada |
| 10 | Pruebas, .deb, docs final, rendimiento | paquete .deb nativo, docs finales, <300 MB RAM, arranque <3 s | .deb construye, docs completas, presupuestos cumplidos | completada |

## Definition of Done (común a todas las etapas)

- `ruff` limpio.
- `mypy` limpio.
- `pytest` verde.
- La app arranca.
- Docs actualizadas.
- `git commit` con mensaje descriptivo.
- Demo reproducible manual.

## Reglas

- Una etapa por vez. No avanzar sin confirmación explícita.
- No simular funciones de hardware. Mostrar "no disponible" con motivo.
- Código y docs en español (es-AR); identificadores en inglés.
- Tests que requieren dispositivo real: `@pytest.mark.integration` y salta si no hay.
