# Interfaz — OpenMobile Suite (ETAPA 2)

## 1. Ventana principal

`MainWindow` combina una sidebar fija de 240 px con un `QStackedWidget` de
contenido y un banner inferior de almacenamiento.

La sidebar se construye desde `openmobile/core/sections.py`; las 10 secciones
son:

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

## 2. Pantalla de Inicio

Muestra únicamente datos reales:

- **Dispositivo conectado:** «Sin dispositivo conectado» mientras no exista
  detección USB/ADB/Fastboot (ETAPA 3).
- **Fabricante / Modelo / Estado:** «—» y «Desconectado».
- **Información básica:** aviso de que la detección se incorpora en la etapa 3.
- **Herramientas disponibles:** plugins de fabricante cargados y lista de
  módulos con su etapa.
- **Historial de operaciones:** últimas entradas de `audit_log`. Si no hay
  ninguna, se muestra «Sin operaciones registradas.».

Al volver a Inicio, la vista se recarga desde `HomeService`.

## 3. Secciones pendientes

`ModulePlaceholderView` informa «Pendiente — se implementa en la etapa N» y
aclara que no muestra datos simulados. En modo limitado, las secciones que
dependen del HDD (Firmware, Administrador de datos, Electrónica) muestran además
un aviso de que no están disponibles.

## 4. Administrador de datos (ETAPA 6)

La sección **Administrador de datos** (clave `data`) se construye desde
`openmobile.ui.data_admin_view.DataAdminView` y ofrece tres tarjetas:

### Backups y Restauración de Aplicaciones

- **Crear Backup de App (APK)...:** lista paquetes instalados (`adb shell pm list
  packages`) y respalda el APK seleccionado al HDD en `backups/`, con nombre
  único (`paquete_serial_apk_<timestamp>.apk`) y escritura atómica (`.part` +
  rename). El archivo nunca se sobrescribe: cada backup genera una fila nueva en
  `app_backups` con ruta relativa, SHA-256, tamaño, fecha, dispositivo y tipo
  (`apk`).
- **Crear Backup de Datos...:** lista paquetes instalados y respalda los datos
  de la aplicación con `adb backup -f <archivo> <paquete>`, guardando el
  archivo `.ab` con nombre único y escritura atómica. La fila en `app_backups`
  se registra con `backup_type = 'data'`. Si el dispositivo no soporta
  `adb backup`, la operación falla de forma controlada sin simular datos.
- **Restaurar Backup Seleccionado:** requiere confirmación tipada
  (`RESTAURAR <paquete>`), verifica el checksum SHA-256 antes de restaurar y
  bloquea si el archivo no existe en HDD o el checksum no coincide.
  - Tipo `apk`: ejecuta `adb -s <serial> install -r <archivo>`.
  - Tipo `data`: ejecuta `adb -s <serial> restore <archivo>`.
  En ambos casos se usa lista de argumentos (sin `shell=True`), con timeout y
  manejo del error real de ADB.
- En modo limitado, la tarjeta se deshabilita por completo.

### Gestión de Aplicaciones (APK)

- **Instalar APK en Dispositivo...:** `adb install -r <archivo>` mostrando el
  error real de ADB si falla.
- **Desinstalar Paquete...:** `adb uninstall <paquete>` con confirmación tipada
  (`DESINSTALAR <paquete>`).
- En modo limitado, ambas acciones se deshabilitan.

### Explorador de Archivos (adb shell)

- Navega por rutas remotas (`adb shell ls -la`), con parseo robusto que soporta
  nombres con espacios y columnas extra (SELinux).
- **Descargar Seleccionado:** `adb pull` de un archivo remoto a una ruta local
  elegida por el usuario.
- **Subir Archivo:** `adb push` de un archivo local a una ruta remota elegida.
- En modo limitado, el explorador se deshabilita.

### Modo limitado

Cuando el HDD no está disponible, la vista muestra un `QLabel` con
`objectName="LimitedWarning"` y el texto «Modo limitado: almacenamiento de
volumen no disponible», y todas las acciones de backup, restauración, APKs y
explorador quedan deshabilitadas.

## 4. Configuración

Muestra el modo de almacenamiento (normal o limitado), las rutas reales del
`StorageManager` (data root, SQLite, caché, staging, firmware, backups,
adjuntos, informes, log), la versión y la licencia.

## 5. Electrónica (ETAPA 8)

La sección **Electrónica** (clave `electronics`) se construye desde
`openmobile.ui.electronics_view.ElectronicsView` e integra:

- **Importación de documentos:** PDF, imágenes y archivos Gerber (RS-274X) al
  HDD en `electronics_dir` (`data_root/electronics`). Cada documento se
  registra en `electronic_documents` con ruta relativa, SHA-256 y tamaño
  (nunca BLOBs).
- **Visor (`DocumentCanvas`):** renderiza páginas PDF (QtPdf), imágenes y
  archivos Gerber en una `QGraphicsScene` con zoom, pan y paginación. Los
  marcadores se dibujan como ítems de escena que se mantienen nítidos bajo
  zoom y pan.
- **Anotaciones por página:** coordenadas normalizadas (0..1) por página,
  persistidas en `electronic_annotations`. Se agregan al hacer clic sobre el
  canvas y persisten entre recreaciones de la vista.
- **Panel de capas (Gerber):** lista de capas con visibilidad y color por capa.
  Alternar una capa re-renderiza el Gerber sin recargar el archivo.
- **Zoom:** botones Acercar / Alejar / Ajustar a la vista con etiqueta de
  porcentaje.
- **Modo limitado:** cuando el HDD no está disponible, se muestra un `QLabel`
  con `objectName="LimitedWarning"` y los botones de importar y cargar quedan
  deshabilitados.

## 6. Configuración

Muestra el modo de almacenamiento (normal o limitado), las rutas reales del
`StorageManager` (data root, SQLite, caché, staging, firmware, backups,
adjuntos, informes, log), la versión y la licencia.

## 7. Plugins de fabricante

El `PluginManager` recorre el paquete `openmobile.plugins`; cada módulo (que no
sea `manager` ni empiece con `_`) debe exponer una instancia de `VendorPlugin`
en el atributo `PLUGIN`:

```python
from openmobile.core.plugin import PluginMetadata, VendorPlugin


class MiPlugin(VendorPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="mi-plugin",
            display_name="Mi fabricante",
            vendors=("MiMarca",),
            capabilities=("detect",),
        )


PLUGIN = MiPlugin()
```

Errores de importación, módulos sin `PLUGIN` o instancias inválidas se registran
en `PluginManager.errors` y en el log; nunca interrumpen el arranque.

## 6. Laboratorio multimarca (ETAPA 7)

La sección **Laboratorio multimarca** (clave `vendor_lab`) se construye desde
`openmobile.ui.vendor_lab_view.VendorLabView` y está integrada en
`openmobile.ui.views.build_section_view`.

Muestra:

- **Lista de plugins de fabricante cargados:** uno por módulo del paquete
  `openmobile.plugins` que exponga `PLUGIN` (instancia de `VendorPlugin`).
- **Tarjeta de detalle por plugin:** título (`display_name` + `plugin_id`),
  descripción, fabricantes, capacidades, prueba de detección con propiedades
  `getprop` editables, fuentes oficiales de firmware (solo URLs de consulta,
  sin descargas), notas del fabricante e información de particiones/modo
  fastboot (referencia).
- **Prueba de detección:** el usuario puede editar las propiedades del
  dispositivo y pulsar "¿Este plugin detecta este dispositivo?". El resultado
  se muestra con color (verde = detectado, rojo = no detectado).
- **Modo limitado:** cuando el almacenamiento de volumen (HDD) no está
  disponible, se muestra un `QLabel` con `objectName="LimitedWarning"`. La
  detección en memoria (propiedades `getprop` editables) y las referencias
  de sólo lectura (fuentes, notas y particiones) siguen habilitadas; solo
  las acciones que escriben en el volumen quedan deshabilitadas.

## 7. Pruebas

Las pruebas de UI usan `pytest-qt` en modo `offscreen`:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q
```
