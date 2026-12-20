# Plugins de fabricante de usuario

OpenMobile Suite permite a los usuarios extender la funcionalidad de detección y soporte de firmware mediante **plugins de fabricante aportados por el usuario**. Estos plugins se cargan dinámicamente desde un directorio de usuario y se integran completamente con la interfaz de la aplicación.

## Requisitos y seguridad

- **Ejecución en proceso**: Los plugins se ejecutan en el mismo proceso que la aplicación principal. **Solo instale plugins de fuentes confiadas**. Los plugins tienen acceso completo a la lógica y datos de la aplicación.
- **Sin metadatos de versiones**: Los plugins no tienen control de versiones. Asegúrese de que los archivos cargados sean compatibles con la versión actual de OpenMobile Suite.
- **Sin dependencias externas**: Los plugins no deben agregar nuevas dependencias. Usen únicamente las bibliotecas disponibles en OpenMobile.

## Creando un plugin

### Plantilla de plugin (Python)

Los plugins pueden ser archivos `.py` individuales o paquetes Python (con `__init__.py`). Deben definir una clase que herede de `VendorPlugin` y exponga una instancia global `PLUGIN`.

```python
from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin


class MiFabricantePlugin(VendorPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="mi-fabricante",
            display_name="Mi Fabricante",
            vendors=("MiMarca",),
            capabilities=("detect",),
            description="Plugin de ejemplo para MiMarca.",
        )

    def detect(self, properties: dict[str, str]) -> bool:
        """Detecta el fabricante basado en propiedades del dispositivo."""
        return "mi_marca" in properties.get("ro.product.manufacturer", "").lower()

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        """Fuentes de firmware opcionales."""
        return ()

    @property
    def partition_info(self) -> dict[str, str]:
        """Información de particiones personalizada."""
        return {}

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        """Mensajes de aviso para el fabricante."""
        return ()


PLUGIN = MiFabricantePlugin()
```

**Validaciones**:
- `plugin_id`: Formato `a-z0-9-`, único globalmente.
- `display_name`: No puede estar vacío.
- `vendors`: Tupla no vacía de identificadores de fabricante (ej: `("Samsung", "Motorola")`).

## Directorio de plugins

Los plugins se buscan en:
1. `OPENMOBILE_PLUGINS_DIR` (si está seteado)
2. `$XDG_DATA_HOME/openmobile-suite/plugins`
3. `$HOME/.local/share/openmobile-suite/plugins`

**Instalación manual**:
- Archivos `.py`: Copie directamente al directorio de plugins.
- Paquetes: Coloque una carpeta con `__init__.py` y el código del plugin.

## Gestión desde la UI

En **Configuración → Plugins de fabricante (usuario)**: 
- Ver la lista de plugins cargados/fallidos.
- Instalar (seleccionar archivo `.py` o carpeta).
- Eliminar (solo plugins de usuario).
- Recargar (forzar recarga de plugins de usuario).

## Distribución de plugins

Los usuarios deben distribuir plugins como:
- Archivos `.py` para plugins simples.
- Carpetas con estructura de paquete para plugins complejos.

**Seguridad**: Firme o verifique el código fuente antes de distribuirlo. OpenMobile Suite no verifica la autenticidad de plugins de terceros.

## Limitaciones

- No se permite modificar el esquema SQLite (`SCHEMA_VERSION` fijo en 7).
- Los plugins no sobreviven a actualizaciones de OpenMobile; deben ser reinstalados manualmente.

## Responsabilidad

OpenMobile Suite no se responsabiliza por fallos o daños causados por plugins de terceros. Use solo plugins de fuentes confiadas.
