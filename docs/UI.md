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

## 4. Configuración

Muestra el modo de almacenamiento (normal o limitado), las rutas reales del
`StorageManager` (data root, SQLite, caché, staging, firmware, backups,
adjuntos, informes, log), la versión y la licencia.

## 5. Plugins de fabricante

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

## 6. Pruebas

Las pruebas de UI usan `pytest-qt` en modo `offscreen`:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q
```
