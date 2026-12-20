# Política de Seguridad

## Versiones soportadas

| Versión | Soporte |
|---|---|
| 0.1.x | Sí |

## Reportar una vulnerabilidad

No abras un issue público para vulnerabilidades explotables. Usá la opción
**Report a vulnerability** de GitHub (Security Advisories del repositorio) o
contactá de forma privada a los responsables del proyecto. Incluí:

- descripción y impacto;
- pasos para reproducir en un entorno aislado;
- versión de OpenMobile Suite, Python y PySide6;
- si aplica, archivo de plugin o salida relevante, sin datos personales.

Se intentará acusar recibo y coordinar una corrección y divulgación responsable.

## Modelo de seguridad de la aplicación

- OpenMobile Suite es una aplicación de escritorio que corre como usuario
  normal, sin privilegios de root y sin servicios de red propios.
- No usa Electron, QtWebEngine ni Docker. No descarga firmware ni ejecuta
  flasheos automáticos desde los plugins integrados.
- `adb` y `fastboot` se invocan con listas de argumentos, timeout y sin
  `shell=True`. Aun así, las acciones de flasheo o desbloqueo pueden borrar datos
  del dispositivo: verificá siempre el archivo y el modelo destino.
- La base SQLite y la caché se guardan en NVMe; firmware, backups, adjuntos y
  exportaciones en el HDD. La base no almacena BLOBs.
- Las credenciales o seriales solo se muestran si el usuario los autoriza en la
  configuración; la interfaz evita exponer el serial por defecto.

## Plugins de usuario

Los plugins de usuario son **código Python que se ejecuta en el mismo proceso
que la aplicación**. Un plugin malicioso o defectuoso tiene acceso a los datos y
permisos del usuario que ejecuta la app. Instalá únicamente plugins de fuentes
confiables y revisá su código antes de instalarlo. La aplicación valida
metadatos, evita colisiones y aísla errores de importación, pero no firma ni
sandboxea plugins de terceros (ver `docs/PLUGINS.md`).

## Alcance de Apple/iPhone

El plugin de Apple/iPhone solo detecta dispositivos USB (`05ac`) y muestra
información y guías oficiales. No restaura, no flashea ni ejecuta herramientas
de Apple. Cualquier integración futura con `usbmuxd`/`pymobiledevice3` deberá
documentar sus permisos y riesgos.
