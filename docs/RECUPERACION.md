# Recuperación asistida (unbricking)

OpenMobile Suite incluye la sección **Recuperación** para diagnosticar y
recuperar dispositivos Android (cualquier fabricante) e iPhone (iOS) que aún
entran en algún modo de arranque o descarga. La suite nunca saltea FRP,
iCloud/Activation Lock ni la firma de firmware, y no empaqueta herramientas
propietarias.

## Qué puede hacer

| Modo detectado | Equipo | Acciones implementadas | Estado |
|---|---|---|---|
| Android recovery (ADB) | Android genérico (todos los VID) | `adb sideload` de ZIP del usuario, reinicio a recovery | `definido` (sin verificación con hardware) |
| Android fastboot | Android genérico y perfiles de fabricante | `fastboot flash`, `fastboot update`, `fastboot -w`, `fastboot flashing unlock`, reinicio | `definido` (sin verificación con hardware) |
| EDL Qualcomm (`05c6:9008`/`f000`) | SoC Qualcomm | `qdl <programador> <rawprogram.xml>` si `qdl` está en PATH | `requiere_herramienta_externa` |
| Download Mode Samsung (`04e8:685d`/`6860`) | Samsung | `heimdall flash --<PARTICIÓN> <imagen>` y `heimdall detect` si `heimdall` está en PATH | `requiere_herramienta_externa` |
| BROM/Preloader MediaTek (`0e8d:2000`) | MediaTek | Solo diagnóstico y guía oficial | `solo_guia` |
| Modo descarga Unisoc (`1e2d:0057`) | Unisoc | Solo diagnóstico y guía oficial | `solo_guia` |
| Download Mode LG (`1004:613e`) | LG | Solo diagnóstico y guía oficial | `solo_guia` |
| Recovery/DFU (`05ac`) | iPhone/iPad | Solo diagnóstico y guía oficial | `solo_guia` |

Estados de capacidad:

- `definido`: implementado y probado con ejecutores falsos en tests; no se
  verificó con hardware real en esta versión.
- `requiere_herramienta_externa`: el comando se ejecuta solo si la herramienta
  está instalada en PATH; no se empaqueta.
- `solo_guia`: la suite detecta el modo, muestra advertencias y pasos oficiales,
  pero no ejecuta ninguna acción destructiva.
- `no_soportado`: sin perfil/capacidad; se muestra el VID/PID en crudo.

Un VID desconocido que aparezca por fastboot o ADB recibe las capacidades
genéricas de Android; no se inventan modos propietarios.

## Seguridad y confirmación

- Las acciones destructivas (`sideload`, `flash`, `update`, `wipe`, `unlock`)
  exigen escribir exactamente `CONFIRMAR RECUPERACION <serial>`.
- Los archivos se validan antes de pedir confirmación: deben existir, ser
  archivos y su SHA-256 se calcula y queda en auditoría (`audit_log`).
- La ejecución usa `CommandRunner`/`run_command` con lista de argumentos
  (nunca `shell=True`), timeout de 600 s y registro del resultado.
- Si falta la herramienta, el modo es `solo_guia` o el archivo no existe, no se
  pide confirmación ni se ejecuta nada.
- La suite no ejecuta `wipe` por ADB (no es un comando estándar de ADB); para
  borrar datos en recovery hay que usar el menú del dispositivo o `fastboot -w`.
- Tras un comando exitoso la UI indica que se verifique el dispositivo
  manualmente; no se declara "recuperado" de forma automática.

## FRP y bloqueos de cuenta

La suite **no elimina ni saltea FRP** (Factory Reset Protection) ni bloqueos de
cuenta, MDM o de operador.

- Solo muestra el estado de FRP como `desconocido` (no se puede consultar sin
  acceso al sistema) y una advertencia antes de cualquier operación.
- La vía legítima es ingresar la cuenta de Google que estaba sincronizada en el
  equipo, recuperar esa cuenta por los canales oficiales de Google o acudir a
  un servicio técnico autorizado con comprobante de compra. En equipos
  gestionados, el administrador de MDM/Android Enterprise.
- Restaurar firmware o hacer factory reset **no elimina FRP**: el equipo volverá
  a pedir la cuenta autorizada.
- No se piden credenciales de Google a la aplicación ni se automatiza el inicio
  de sesión.

## iOS (iPhone/iPad)

- Se detecta Recovery/DFU por VID `05ac` y nombre de producto.
- Solo se ofrece diagnóstico y guía oficial (Finder, Apple Devices, iTunes o
  servicio oficial). La suite no flashea, no restaura y no descarga IPSW.
- Un IPSW solo sirve si Apple lo firma en ese momento y el usuario lo aporta de
  canales oficiales; no se puede instalar firmware sin firma.
- Activation Lock y el passcode no se pueden eludir: un equipo con bloqueo de
  activación seguirá pidiendo la cuenta de Apple aunque se restaure.
- Apple no permite desbloqueo genérico de bootloader.

## Herramientas externas opcionales

No se empaquetan en `.deb`, `.rpm`, Arch, AppImage ni ZIP de Windows:

- `adb` y `fastboot` (Android SDK `platform-tools` o paquetes del sistema).
- `heimdall` para Samsung en modo download (Odin no tiene CLI libre empaquetada).
- `qdl` para Qualcomm EDL; el usuario aporta el programador firehose y el
  `rawprogram*.xml` correctos para su modelo.
- Para MediaTek, Unisoc, LG y iOS la suite solo muestra guía oficial; no
  ejecuta `mtkclient`, `spd_dump`, LGUP ni `idevicerestore`.

La detección se hace con `shutil.which` en tiempo de ejecución. Si la
herramienta no está en PATH, la UI lo indica y deshabilita la ejecución.

## Limitaciones

- No repara daños de hardware (placa, NAND/UFS, batería, baseband).
- No saltea FRP, iCloud/Activation Lock, passcode, MDM, bloqueo de operador,
  Secure Boot, autenticación EDL/BROM ni anti-rollback.
- No descarga firmware ni busca imágenes: el usuario debe aportar el firmware
  oficial correcto para el modelo y región.
- No permite elegir dispositivo por serial en `heimdall`/`qdl`; con varios
  equipos conectados hay que operar manualmente.
- `adb`/`fastboot`/`heimdall`/`qdl` están implementados pero no verificados con
  hardware real en esta versión; EDL autenticado y modos propietarios no están
  integrados.

## Uso

1. Conecte el dispositivo en modo recovery, fastboot, EDL, download o DFU.
2. Abra la sección **Recuperación** en la barra lateral.
3. Seleccione el dispositivo detectado y pulse **Diagnosticar**.
4. Revise modo, capacidad, herramienta y advertencias; seleccione una acción
   solo si está habilitada, aporte los archivos y escriba la confirmación.
5. Exporte o revise el resultado en la auditoría; verifique el estado del
   dispositivo manualmente.
