# Demo reproducible — OpenMobile Suite (ETAPA 10)

Demo que ejecuta flujos reales de la aplicación **sin dispositivo Android y sin
tocar la DB real** (`~/.local/share/openmobile-suite`). Usa almacenamiento
temporal (por defecto `${TMPDIR:-/tmp}/openmobile-suite-demo`) mediante las variables de entorno
`OPENMOBILE_LOCAL_SHARE` y `OPENMOBILE_DATA_ROOT`.

## Ejecutar

```bash
cd openmobile-suite
bash scripts/demo.sh
```

El script ejecuta dos escenarios:

1. **Arranque normal** — `OPENMOBILE_DATA_ROOT` apunta a `$OPENMOBILE_DEMO_ROOT/data_root`
   (disponible y escribible): almacén normal, DB migrada a `SCHEMA_VERSION=7`.
2. **Arranque limitado** — `OPENMOBILE_DATA_ROOT` apunta a una ruta inexistente:
   `StorageManager.limited_mode == True` y nunca se crea un directorio bajo `/`.

## Qué demuestra (flujos reales, datos de prueba generados, no simulados)

- **Electrónica (ETAPA 8):** importa un PDF, una imagen PNG y un archivo Gerber
  generados en el momento al directorio `electronics/` del HDD temporal, los
  registra en `electronic_documents` (ruta relativa, SHA-256, tamaño, sin BLOBs)
  y agrega un marcador persistido en `electronic_annotations` que sobrevive a
  la reinstanciación del servicio.
- **Servicio técnico / CRM (ETAPA 9):** crea cliente, equipo, orden de trabajo
  e ítem; verifica que el total es `sum(quantity * unit_price)`; exporta la
  orden a CSV y PDF bajo `export_dir/`.
- **Modo limitado:** verifica que la app detecta la ausencia del HDD y entra en
  modo limitado sin crear directorios en `/`.

## Archivos de prueba

Los archivos PDF/imagen/Gerber se generan dentro del script (`scripts/demo_run.py`)
con la biblioteca estándar de Python, por lo que no hay dependencias externas ni
datos simulados presentados como reales.

## Limitación

No se lanza la ventana gráfica (`QT_QPA_PLATFORM=offscreen` solo para evitar
necesitar servidor X); el demo valida la lógica de servicios y persistencia, que
es la parte no simulable del arranque. La apertura de la ventana se valida por
separado en la verificación obligatoria del `.deb`.
