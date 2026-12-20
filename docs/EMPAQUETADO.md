# Guía de Empaquetado - OpenMobile Suite

Este documento describe el proceso de generación del paquete nativo `.deb` para Debian 13.

## Filosofía de Empaquetado
- **Sin Root:** El script de construcción no requiere `sudo` (usa `fakeroot` internamente).
- **Aislamiento:** La aplicación se instala en `/opt/openmobile-suite`.
- **Lanzador Dinámico:** Se instala un script en `/usr/bin/openmobile-suite` que inyecta el `PYTHONPATH` necesario para usar las librerías del sistema.

## Estructura del Paquete
El paquete sigue el estándar de Debian:
- `/opt/openmobile-suite/`: Código fuente, `scripts/migrate_*.sql` (las migraciones SQL que el adaptador busca en `<code_dir>/scripts`) y licencia.
- `/usr/bin/openmobile-suite`: Ejecutable de entrada.
- `/usr/share/applications/`: Archivo `.desktop` para integración con el escritorio.
- `/usr/share/icons/`: Icono de la aplicación en formato SVG.

## Instrucciones de Construcción

Para generar el paquete:

```bash
# Otorgar permisos de ejecución al script
chmod +x scripts/build_deb.sh

# Ejecutar el script
./scripts/build_deb.sh
```

El resultado se encontrará en `dist/openmobile-suite_0.1.0_all.deb`.

## Dependencias de Construcción
- `dpkg-deb`: Herramienta estándar de Debian.
- `fakeroot`: Para simular permisos de root durante la creación del archivo.
- `tar`, `gzip`: Para la compresión de datos.

## Verificación del Paquete
Para inspeccionar el contenido del paquete generado:

```bash
# Ver información del control
dpkg-deb -I dist/openmobile-suite_0.1.0_all.deb

# Listar archivos contenidos
dpkg-deb -c dist/openmobile-suite_0.1.0_all.deb

# Validar sin instalar: extraer y arrancar el código empaquetado
rm -rf /tmp/opencode/debroot && dpkg-deb -x dist/openmobile-suite_0.1.0_all.deb /tmp/opencode/debroot
cd /tmp/opencode
OPENMOBILE_LOCAL_SHARE=/tmp/opencode/deb_share OPENMOBILE_DATA_ROOT=/tmp/opencode/deb_data \
QT_QPA_PLATFORM=offscreen PYTHONPATH=/tmp/opencode/debroot/opt/openmobile-suite \
timeout 5 /home/rodrigo/proyectos/openmobile-suite/.venv/bin/python -m openmobile
```
