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
| `plugins` | Plugins de fabricante (`VendorPlugin`): Motorola, Samsung, Xiaomi, Pixel, OnePlus. | `plugins/` |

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

## 9. Interfaz y plugins (ETAPA 2)

- `core/sections.py`: fuente única de las 10 secciones de la sidebar.
- `ui/main_window.py`: ventana principal con sidebar y `QStackedWidget` para la
  navegación; banner inferior con el estado del almacenamiento.
- `ui/views.py`: `HomeView` (estado vacío real e historial desde `audit_log`),
  `ModulePlaceholderView` (módulos pendientes, sin datos simulados) y
  `SettingsView` (rutas reales, versión).
- `ui/theme.py`: QSS del tema oscuro.
- `services/home_service.py`: `HomeService.snapshot()` compone dispositivo,
  plugins, últimas operaciones y estado de storage. La UI solo consume servicios.
- `plugins/manager.py`: `PluginManager.discover()` importa los módulos del
  paquete `openmobile.plugins` que expongan `PLUGIN` (instancia de
  `VendorPlugin`, definido en `core/plugin.py`). Un plugin roto se registra en
  `errors` y no interrumpe el arranque.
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
- Arranque (`app.py`): registra `storage_check` y `app_start` en `audit_log`, y
  guarda el estado en `storage_state`.
- Pruebas de UI con `pytest-qt` en modo `offscreen`; no requieren servidor
  gráfico ni dispositivo real.
