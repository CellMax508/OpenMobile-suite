# Almacenamiento híbrido NVMe / HDD

> Política de almacenamiento de OpenMobile Suite (ETAPA 1).

## 1. Ubicaciones

| Contenido | Ubicación | Medio | Motivo |
|-----------|-----------|-------|--------|
| Código, venv, `.git`, builds | `~/proyectos/openmobile-suite` | NVMe (raíz) | compilación y arranque rápidos |
| SQLite principal, WAL, logs, caché, miniaturas | `~/.local/share/openmobile-suite/` | NVMe | latencia baja, transacciones |
| Configuración | `~/.config/openmobile-suite/` | NVMe | estándar XDG |
| Firmware, backups, imágenes de PCB, PDFs, esquemas, informes exportados, adjuntos, documentos electrónicos (PDF/imagen/Gerber) | `/mnt/datos/openmobile-suite/` | HDD USB | volumen, no requiere latencia |
| Staging temporal de flasheo | `~/.cache/openmobile-suite/staging/` | NVMe | fastboot lee rápido; se borra al terminar |

## 2. Variables de entorno

- `OPENMOBILE_DATA_ROOT`: root de datos en HDD. Default: `/mnt/datos/openmobile-suite`.
- `OPENMOBILE_CACHE_DIR`: directorio de caché en NVMe. Default:
  `~/.cache/openmobile-suite`.

Ambas son sobrescribibles por el usuario para entornos de prueba o despliegue.

## 3. StorageManager

`StorageManager` (capa `core` o `adapters`, definido en la ETAPA 1) centraliza
todas las rutas de la aplicación. Expone:

- `data_root()` → path al data root (HDD)
- `cache_dir()` → path al caché (NVMe)
- `db_path()` → path al archivo SQLite principal
- `log_path()` → path al archivo de log rotado
- `firmware_dir()`, `backup_dir()`, `attachments_dir()`, `export_dir()` → subdirectorios del HDD
- `staging_dir()` → path de staging NVMe

## 4. Reglas de almacenamiento

1. **La DB nunca guarda BLOBs.** Solo rutas relativas al data root, SHA-256 y
   tamaño de los archivos grandes.
2. **Verificación al arranque.** Se comprueba que el data root esté montado y
   sea escribible. Si no, entra en **modo limitado**: banner visible, se
   deshabilitan firmware/backups/adjuntos, y **nunca** se crea el data root
   dentro de `/`.
3. **Escrituras grandes al HDD:** streaming por bloques de 8 MB, `fsync`,
   SHA-256 y verificación posterior. Se usa archivo temporal `.part` + rename
   atómico. Si el HDD se desconecta, se aborta sin dejar archivos parciales.
4. **SQLite:** `journal_mode=WAL`, `synchronous=NORMAL`,
   `foreign_keys=ON`, `busy_timeout=5000`. Backup online con `VACUUM INTO`
   al HDD.
5. **Antes de flashear:** copiar la imagen al staging NVMe, verificar checksum y
   recién entonces ejecutar fastboot.

### Informes del servicio técnico (ETAPA 9)

Los informes de órdenes de trabajo (CSV y PDF) se escriben en el HDD bajo
`export_dir` (`data_root/exports`), elegidos por el usuario mediante
`QFileDialog`. La base de datos no guarda BLOBs: solo los archivos de informe
viven en el HDD. En modo limitado, la exportación queda deshabilitada y no se
crean directorios alternativos.

### Capturas de pantalla (Herramientas Android)

Las capturas de `adb exec-out screencap -p` se guardan en el HDD bajo
`attachments_dir/screenshots` (`data_root/attachments/screenshots`) con nombre
único, SHA-256 y registro en auditoría; la DB no guarda BLOBs. En modo limitado
la captura se rechaza con `RuntimeError` antes de crear directorios; el shell
ADB y el control de entrada (que no escriben en el HDD) siguen disponibles.

## 5. Modo limitado

Cuando el data root (HDD) no está disponible al arranque:

- La aplicación sigue arrancando y es usable en funciones básicas (diagnóstico
  local, lectura de configuración).
- Se muestra un banner visible indicando "Modo limitado: almacenamiento de
  volumen no disponible".
- Se deshabilitan: firmware, backups, adjuntos, exportación de informes a HDD.
- No se crea ningún directorio bajo `/` como sustituto del data root.

## 6. Presupuestos

- < 300 MB RAM en reposo.
- Arranque < 3 s.
- DB < 50 MB sin adjuntos.
- Ningún archivo > 5 MB queda en el NVMe fuera de builds/venv (prueba
  automatizada).
