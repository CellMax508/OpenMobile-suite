# Arquitectura — OpenMobile Suite

> Documento de referencia de las ETAPAS 1 y 2. Describe las capas, módulos,
> interfaz y flujo de datos de la aplicación. Se mantiene actualizado a medida
> que avanza el proyecto.

## 1. Visión general

OpenMobile Suite es una aplicación de escritorio para diagnóstico, gestión de
firmware, backup de datos y servicio técnico de dispositivos móviles Android.
Corre como usuario normal sobre Debian 13 (x86_64) y está escrita en Python 3.13
con PySide6 (Qt 6) para la interfaz y SQLite para la persistencia.

No usa Electron, ni QtWebEngine, ni frameworks pesados de inyección de
dependencias. La inyección es simple: los colaboradores se pasan por el
constructor.

## 2. Capas

El paquete `openmobile/` se organiza en cinco capas:

| Capa | Responsabilidad | Contiene |
|------|-----------------|----------|
| `ui` | Interfaz de usuario (PySide6): ventanas, widgets, sidebar, navegación. | `ui/` |
| `services` | Casos de uso y lógica de aplicación que coordinan capas inferiores. | `services/` |
| `core` | Dominio y modelos de negocio, entidades, valores, reglas de negocio. | `core/` |
| `adapters` | Adaptadores a sistemas externos: ADB, fastboot, SQLite, filesystem, plugins. | `adapters/` |
| `plugins` | Plugins de fabricante (`VendorPlugin`): Motorola, Samsung, Xiaomi, Pixel, OnePlus, OPPO, Sony, Nothing y Apple/iPhone (9 plugins). | `plugins/` |

### Principios de capas

- `ui` solo habla con `services`. Nunca accede a adaptadores ni DB directamente.
- `services` orquesta `core` (modelos) y `adapters` (persistencia/hardware).
- `core` no conoce ni `ui` ni `services`: es puro dominio.
- `adapters` implementan puertos definidos en `core` o protocolos propios.
- `plugins` implementan la interfaz `VendorPlugin` definida en `core` o `adapters`.

## 3. Flujo de datos

```
Usuario -> UI (PySide6) -> Service (caso de uso) -> Core (modelo/regla)
                                             -> Adapter (SQLite / ADB / fastboot / fs)
```

1. El usuario interactúa con la UI.
2. La UI llama a un servicio pasándole datos de entrada (DTOs o modelos).
3. El servicio aplica reglas de negocio del core y persiste/lee vía adaptadores.
4. El servicio devuelve un resultado a la UI, que lo renderiza.
5. El event bus interno (Qt signals) propaga eventos de hotplug y progreso
   sin acoplar capas.

## 4. Event bus

La comunicación asíncrona (detección de dispositivos USB, progreso de flasheo,
estado de storage) se hace con señales de Qt. Los servicios emiten; la UI se
suscribe. No hay un bus global centralizado: cada colaborador expone sus propias
señales.

## 5. Almacenamiento híbrido (resumen)

Ver `docs/ALMACENAMIENTO.md`. Puntos clave para la arquitectura:

- `StorageManager` centraliza todas las rutas (NVMe para DB/logs/caché, HDD para
  firmware/backups/adjuntos).
- La DB nunca guarda BLOBs: solo rutas relativas, SHA-256 y tamaño.
- Modo limitado si el HDD no está disponible: banner visible, funcionalidades
  de volumen deshabilitadas, nunca crear el data root dentro de `/`.

## 6. Seguridad

- Prohibido: bypass de FRP, eliminar antirrobo, cambiar IMEI/serial, acceder a
  datos sin autorización.
- Operaciones destructivas requieren confirmación tipada y quedan en `audit_log`.
- La app no corre como root.
- Verificar SHA-256 antes de flashear.

## 7. Internacionalización

i18n con Qt Linguist. Español (es-AR) como idioma base. Los identificadores de
código van en inglés; la documentación y los strings de usuario, en español.

## 8. Electrónica (ETAPA 8)

La sección Electrónica se construye desde `openmobile.ui.electronics_view.ElectronicsView`
y usa `openmobile.ui.electronics_canvas.DocumentCanvas` para el renderizado.

- `core/electronics/gerber_parser.py`: parser propio RS-274X (sin dependencias nuevas).
  Devuelve un `GerberDocument` con capas (`GerberLayer`, cada una con `visible: bool`),
  líneas y flashes. Reconoce `%FSLAX..Y..*%`, `%MOMM*%`/`%MOIN*%`, apertures `%ADD..*%`,
  coordenadas `X/Y/D`, `M02`/`M30` (fin de programa) y emite advertencias para comandos
  no soportados.
- `services/electronics_service.py`: `ElectronicsService`. Importa documentos (PDF,
  imagen, Gerber) al `electronics_dir` del HDD con nombre único, SHA-256 y tamaño.
  Gestiona anotaciones por página (coordenadas 0..1) con `ON DELETE CASCADE`.
- `ui/electronics_view.py`: `ElectronicsView`. Panel de importación, lista de
  documentos, visor, panel de capas Gerber (visibilidad/color por capa) y
  advertencia de modo limitado (`LimitedWarning`).
- `ui/electronics_canvas.py`: `DocumentCanvas(QGraphicsView)`. Renderiza PDF (QtPdf),
  imágenes y Gerber en `QGraphicsScene` con zoom, pan, paginación y superposición de
  marcadores. `fit_to_view` consume la bandera `_fit_pending` para evitar recursión
  infinita con `_render_current_page`.

Modo limitado: si el HDD no está disponible al arranque, la sección muestra banner
visible y deshabilita importar/cargar, sin crear el data root dentro de `/`.

## 10. Servicio técnico (ETAPA 9)

La sección Servicio técnico se construye desde `openmobile.ui.service_center_view.ServiceCenterView`
y usa `openmobile.services.service_center_service.ServiceCenterService` para la lógica de negocio.

- `scripts/migrate_007_service_center.sql`: crea 5 tablas en SQLite NVMe — `clients`, `equipment`,
  `work_orders`, `work_order_items` y `spare_parts` — con claves foráneas (`ON DELETE SET NULL`
  para cliente/equipo, `ON DELETE CASCADE` para ítems de orden), `CHECK` constraints
  (status válidos, quantity > 0, unit_price >= 0, stock >= 0) e índices. Sin BLOBs.
- `services/service_center_service.py`: `ServiceCenterService` con CRUD completo de clientes,
  equipos, órdenes de trabajo, ítems y repuestos; validaciones con `ValueError` (status/kind
  inválidos, quantity <= 0, nombre vacío, stock negativo, FK inexistente); total de orden =
  suma(quantity * unit_price); cada mutación registra `AuditService.log(action, result, target=...)`.
  Genera informes `build_order_report_html` y `build_order_report_csv` que devuelven `str` (la
  vista escribe el archivo en el HDD vía `export_dir`). En modo limitado, exportar falla con
  `RuntimeError` claro sin crear directorios alternativos.
- `ui/service_center_view.py`: `ServiceCenterView` con pestañas Clientes, Equipos, Órdenes y
  Repuestos. Diálogos de alta/edición (`_ClientDialog`, `_EquipmentDialog`, `_WorkOrderItemDialog`,
  `_SparePartDialog`), confirmación al borrar, resaltado de repuestos bajo stock con
  `QColor("#ffcccc")`, exportación CSV/PDF mediante `QFileDialog` a `export_dir` (PDF con
  `QPdfWriter` + `QTextDocument`), advertencia `QLabel` `objectName="LimitedWarning"` visible en
  modo limitado y exportaciones deshabilitadas (el resto de la UI sigue usable porque la DB está
  en NVMe).
- Dataclasses `@dataclass(frozen=True)`: `Client`, `Equipment`, `WorkOrder`, `WorkOrderItem`,
  `SparePart`, `WorkOrderDetail`.

## 11. Herramientas Android (ETAPA 10)

- `adapters/commands.py`: además de `run_command` (texto), incorpora
  `BinaryCommandResult`, `BinaryCommandRunner` y `run_command_bytes` para
  comandos con salida binaria (`adb exec-out screencap -p`), siempre con lista
  de argumentos, timeout y sin `shell=True`.
- `services/android_tools_service.py`: `AndroidToolsService` con
  `shell(serial, command)`, `tap`, `swipe`, `keyevent` y `screenshot`. Valida
  serial (`[A-Za-z0-9._:-]+`), coordenadas >= 0, duración 1..60000 ms y
  keycodes (`[A-Za-z0-9_]+`); cada acción registra `AuditService.log`. La
  captura verifica la firma PNG, se guarda en
  `data_root/attachments/screenshots` con nombre único, tamaño y SHA-256, y en
  modo limitado lanza `RuntimeError` sin crear directorios.
- `ui/android_tools_view.py`: `AndroidToolsView` (clave `android_tools`,
  conectada en `ui/views.py` antes de `vendor_lab`) con selector de dispositivo
  de `DeviceService`, salida de shell, vista previa de captura, controles de
  entrada y `LimitedWarning` con captura deshabilitada en modo limitado.
- `tests/test_android_tools.py`: 14 pruebas (servicio con runners grabadores,
  validaciones, errores, auditoría, PNG en HDD, modo limitado, UI pytest-qt y
  wiring en `MainWindow`). Sin cambios de esquema: `SCHEMA_VERSION` sigue en 7.

## 9. Interfaz y plugins (ETAPA 2)

- `core/sections.py`: fuente única de las 11 secciones de la sidebar.
- `ui/main_window.py`: ventana principal con sidebar y `QStackedWidget` para la
  navegación; banner inferior con el estado del almacenamiento.
- `ui/views.py`: `HomeView` (estado vacío real e historial desde `audit_log`),
  `ModulePlaceholderView` (módulos pendientes, sin datos simulados) y
  `SettingsView` (rutas reales, versión).
- `ui/theme.py`: QSS del tema oscuro.
- `services/home_service.py`: `HomeService.snapshot()` compone dispositivo,
  plugins, últimas operaciones y estado de storage. La UI solo consume servicios.
- `plugins/manager.py`: `PluginManager` con métodos `discover()`, `install()`, `remove()` y `reload()`. Importa plugins built-in del paquete `openmobile.plugins` que expongan `PLUGIN` (instancia de `VendorPlugin`, definido en `core/plugin.py`) y plugins de usuario desde `OPENMOBILE_PLUGINS_DIR` (archivos `.py` y paquetes). Un plugin roto se registra en `errors` y no interrumpe el arranque.
- `core/plugin.py`: interfaz `VendorPlugin` ampliada con `get_plugin_id()` (devuelve `metadata.plugin_id`, para evitar acceso directo desde los plugins) y `reload()` que refresca sus atributos internos si es necesario.
- `core/plugin.py`: define `VendorPlugin` (clase base abstracta), `PluginMetadata`
  y `FirmwareSource`. Interfaz ampliada en ETAPA 7 con `detect(properties)`
  (detección por propiedades getprop, sin hardware), `firmware_sources` (URLs
  oficiales de consulta, sin descargas), `partition_info` y
  `manufacturer_notices`.
- `plugins/pixel.py`: `PixelPlugin` (`PLUGIN = PixelPlugin()`). Detecta Google
  Pixel por `ro.product.manufacturer`/`ro.product.brand`, modelo `Pixel*` o
  codenames de dispositivo. Fuentes: Android Flash Tool e imágenes de fábrica
  de Google.
- `plugins/motorola.py`: `MotorolaPlugin` (`PLUGIN = MotorolaPlugin()`).
  Detecta Motorola por `ro.product.manufacturer`/`ro.product.brand`, modelos
  `moto*` o codenames de dispositivo. Fuentes: portal de soporte oficial de
  Motorola y Motorola Software Repair.
- `plugins/samsung.py`: `SamsungPlugin` (`PLUGIN = SamsungPlugin()`).
  Detecta Samsung Galaxy por `ro.product.manufacturer`/`ro.product.brand`,
  modelos `Galaxy*`/`SM-*` o codenames de dispositivo. Fuentes: Samsung
  Smart Switch y soporte oficial de Samsung. Incluye modo Download (Odin)
  y particiones AP/BL/CP/CSC.
- `plugins/xiaomi.py`: `XiaomiPlugin` (`PLUGIN = XiaomiPlugin()`).
  Detecta Xiaomi, Redmi y POCO por `ro.product.manufacturer`/`ro.product.brand`
  o modelos `Mi`/`Redmi`/`POCO`. Fuentes: Mi Unlock Tool y soporte oficial
  de Xiaomi. Incluye particiones boot/system/vendor/vbmeta/super/dtbo.
- `plugins/oneplus.py`: `OnePlusPlugin` (`PLUGIN = OnePlusPlugin()`).
  Detecta OnePlus por `ro.product.manufacturer`/`ro.product.brand` o modelos
  `OnePlus*`. Fuentes: OxygenOS / soporte oficial de OnePlus.
- `plugins/oppo.py`: `OppoPlugin` (`PLUGIN = OppoPlugin()`).
  Detecta OPPO y realme por `ro.product.manufacturer`/`ro.product.brand`
  o modelos `OPPO*`/`realme*`. Fuentes: soporte oficial de OPPO y realme.
- `plugins/sony.py`: `SonyPlugin` (`PLUGIN = SonyPlugin()`).
  Detecta Sony Xperia por `ro.product.manufacturer`/`ro.product.brand`
  o modelos `Xperia*`. Fuentes: Sony Xperia Companion y soporte oficial
  de Sony Xperia.
- `plugins/nothing.py`: `NothingPlugin` (`PLUGIN = NothingPlugin()`).
  Detecta Nothing Phone por `ro.product.manufacturer`/`ro.product.brand`,
  modelos `Phone (1)`/`(2)`/`(2a)`/`(3)` o codenames spacewar/pong/pacman/tetris.
  Fuentes: soporte oficial de Nothing.
- `plugins/apple.py`: `ApplePlugin` (`PLUGIN = ApplePlugin()`). Detecta Apple/iPhone
  por `ro.product.manufacturer`/`ro.product.brand` == "apple" O por VID USB
  `05ac` (case-insensitive, con o sin `0x`) de `usb.vendor_id`, o la combinación
  `usb.vendor_id:usb.product_id` cuyo VID sea `05ac`. No ejecuta comandos de
  hardware. Fuentes: solo URLs oficiales de Apple de consulta (sin descargas,
  sin checksums y sin URLs directas de IPSW inventados). La suite no flashea ni
  restaura iPhones; es una tarjeta informativa con guía de recuperación y aviso
  de que Apple no permite desbloqueo genérico de bootloader.
- `ui/vendor_lab_view.py`: `VendorLabView` (clave `vendor_lab`). Lista los
  plugins cargados, muestra metadatos y capacidades, permite probar la detección
  con propiedades getprop editables, y muestra fuentes oficiales y notas del
  fabricante. Usa `QStackedWidget` para evitar `deleteLater` al cambiar de
  tarjeta; en modo limitado muestra `QLabel` con `objectName="LimitedWarning"`
  y la detección en memoria permanece habilitada.
- `core/firmware`: catálogo persistido en SQLite, modelos de dominio y lógica de
  verificación SHA-256 y staging en NVMe.
- `services/flashing_service.py`: orquestación de flasheo guiado con fastboot
  y confirmación tipada.
- `core/recovery/`: modelos (`RecoveryMode`, `RecoveryCapability`,
  `RecoveryPlan`), perfiles por VID/PID con comodín por fabricante y matriz de
  capacidades honesta (`definido`, `requiere_herramienta_externa`, `solo_guia`,
  `no_soportado`).
- `adapters/recovery/`: backends ADB, fastboot, EDL Qualcomm (`qdl`), modo
  download Samsung (`heimdall`), iOS (solo detección/guía) y localizador de
  herramientas en PATH. No empaqueta herramientas propietarias.
- `services/recovery_service.py`: diagnóstico, validación de archivos con
  SHA-256, confirmación tipada `CONFIRMAR RECUPERACION <serial>`, ejecución vía
  `CommandRunner` y auditoría. Nunca ejecuta en modos `solo_guia` ni en iOS;
  nunca saltea FRP, Activation Lock ni firma de IPSW.
- `ui/recovery_view.py`: sección **Recuperación** integrada en `MainWindow`;
  acciones dependientes del modo, herramienta y archivos seleccionados.
- Arranque (`app.py`): registra `storage_check` y `app_start` en `audit_log`, y
  guarda el estado en `storage_state`.
- Pruebas de UI con `pytest-qt` en modo `offscreen`; no requieren servidor
  gráfico ni dispositivo real.
