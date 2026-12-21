# Interfaz — OpenMobile Suite (ETAPA 2)

## 1. Ventana principal

`MainWindow` combina una sidebar fija de 240 px con un `QStackedWidget` de
contenido y un banner inferior de almacenamiento.

La sidebar se construye desde `openmobile/core/sections.py`; las 11 secciones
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
  módulos pendientes.
- **Historial de operaciones:** últimas entradas de `audit_log`. Si no hay
  ninguna, se muestra «Sin operaciones registradas.».

Al volver a Inicio, la vista se recarga desde `HomeService`.

## 3. Secciones pendientes

`ModulePlaceholderView` informa «Módulo pendiente.» y aclara que no muestra
datos simulados. En modo limitado, las secciones que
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

## 5. Herramientas Android (ETAPA 10)

La sección **Herramientas Android** (clave `android_tools`) se construye desde
`openmobile.ui.android_tools_view.AndroidToolsView` y usa
`openmobile.services.android_tools_service.AndroidToolsService`. Reemplaza al
antiguo placeholder e incorpora:

- **Selector de dispositivo:** combo con los dispositivos ADB detectados por
  `DeviceService` (serial, modelo y estado) y botón Actualizar que ejecuta
  `DeviceService.scan()`.
- **Shell ADB:** campo de comando + botón Ejecutar; ejecuta
  `adb [-s serial] shell <comando>` sin shell local y muestra la salida o el
  error real de `adb` en un `QPlainTextEdit` de solo lectura.
- **Captura de pantalla:** `adb [-s serial] exec-out screencap -p` (salida
  binaria vía `run_command_bytes`), validación de la firma PNG, guardado en
  `data_root/attachments/screenshots` con nombre único y SHA-256, vista previa
  con `QPixmap` y registro en auditoría (`android.screenshot`).
- **Control de entrada:** tap (X/Y), swipe (X1/Y1/X2/Y2 + duración en ms) y
  teclas (`KEYCODE_*`) mediante `adb shell input tap|swipe|keyevent`, con
  validación previa de coordenadas, duración y keycode.

Errores y validaciones se muestran en una etiqueta de estado y en la salida,
sin diálogos modales que bloqueen. En modo limitado se muestra un `QLabel`
`objectName="LimitedWarning"` y se deshabilita la captura de pantalla (se
guarda en el HDD); el shell y el control de entrada siguen disponibles porque
no escriben en el volumen.

## 6. Servicio técnico (ETAPA 9)

La sección **Servicio técnico** (clave `service`) se construye desde
`openmobile.ui.service_center_view.ServiceCenterView` y se alimenta de
`openmobile.services.service_center_view.ServiceCenterService` (ver
`docs/ARQUITECTURA.md`, sección 10).

Ofrece cuatro pestañas:

- **Clientes:** tabla con ID, nombre, documento, teléfono y email. Botones
  Agregar, Editar (diálogo con `QInputDialog`/`QLineEdit`) y Eliminar con
  confirmación (`QMessageBox`). Los equipos y órdenes vinculados quedan con
  cliente sin asignar (`ON DELETE SET NULL`).
- **Equipos:** tabla con ID, cliente, marca, modelo, serial, estado y problema.
  Alta/edición con selector de cliente y combo de estado. Eliminación con
  confirmación; las órdenes vinculadas quedan con equipo sin asignar.
- **Órdenes:** tabla con ID, cliente, equipo, estado, total y resumen. Detalle
  con tabla de ítems (tipo, descripción, cantidad, subtotal), cambio de estado
  (`QInputDialog.getItem`), agregar/editar/eliminar ítems con cantidad y precio
  unitario, y botones **Exportar CSV** y **Exportar PDF** (`QFileDialog` a
  `export_dir`; PDF con `QPdfWriter` + `QTextDocument`). El total se calcula
  como suma(quantity * unit_price).
- **Repuestos:** tabla con ID, nombre, código, cantidad, stock mínimo, precio
  unitario y estado. Las filas con `quantity <= min_stock` se resaltan con
  `QColor("#ffcccc")` y el estado "BAJO STOCK". Alta, edición y eliminación.

En modo limitado, se muestra un `QLabel` con `objectName="LimitedWarning"` y
los botones de exportación quedan deshabilitados; el resto de la UI sigue
usable porque la base de datos vive en NVMe.

## 6. Configuración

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
adjuntos, informes, log), la versión y la licencia. Incluye la nueva tarjeta
**Plugins de fabricante (usuario)** con lista, install/remove/reload y aviso de seguridad.

## 7. Plugins de fabricante (usuario)

El `PluginManager` recorre el paquete `openmobile.plugins` y el directorio de plugins de usuario (`~/.local/share/openmobile-suite/plugins`).

### Plugins internos (built-in)
Cada módulo en `openmobile.plugins` (que no sea `manager` ni empiece con `_`) debe exponer una instancia de `VendorPlugin` en el atributo `PLUGIN`.

### Plugins de usuario
Se cargan dinámicamente usando `importlib.util` con aislamiento de fallos:
- Los errores de importación o metadatos inválidos se registran en `PluginManager.errors` pero no rompen la aplicación.
- Se gestionan desde **Configuración → Plugins de fabricante (usuario)** mediante una tarjeta dedicada que permite:
  - **Instalar**: Copia un `.py` o carpeta al directorio de usuario y recarga.
  - **Eliminar**: Borra el plugin del disco (solo usuario).
  - **Recargar**: Fuerza un redescubrimiento de todos los plugins.
  - **Crear plantilla**: Genera un archivo `.py` de ejemplo para nuevos desarrolladores.

Los cambios en los plugins emiten una señal `plugins_changed` que actualiza automáticamente la pantalla de **Inicio** y el **Laboratorio multimarca**.

### Seguridad
Los plugins de usuario se ejecutan en el proceso de la aplicación. Se advierte al usuario de instalar solo fuentes confiables.


## 6. Laboratorio multimarca (ETAPA 7)

La sección **Laboratorio multimarca** (clave `vendor_lab`) se construye desde
`openmobile.ui.vendor_lab_view.VendorLabView` y está integrada en
`openmobile.ui.views.build_section_view`.

Muestra:

- **Lista de plugins de fabricante cargados:** uno por módulo del paquete
  `openmobile.plugins` que exponga `PLUGIN` (instancia de `VendorPlugin`).
- **Tarjeta de detalle por plugin:** título (`display_name` + `plugin_id`),
  descripción, fabricantes, capacidades, prueba de detección con propiedades
  `getprop` u opciones USB editables (para Apple/iPhone se utiliza detección por
  VID USB `05ac` con selector VID/PID en lugar de `getprop`), fuentes oficiales de
  firmware (solo URLs de consulta, sin descargas), notas del fabricante e
  información de particiones/modo fastboot (referencia).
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
