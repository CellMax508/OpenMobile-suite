"""Plugin de fabricante: Motorola."""

from __future__ import annotations

from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin


class MotorolaPlugin(VendorPlugin):
    """Detección y fuentes oficiales de firmware para dispositivos Motorola.

    La detección se basa exclusivamente en propiedades tipo getprop
    (ro.product.manufacturer, ro.product.model, ro.build.version.release...),
    sin ejecutar ningún comando de hardware.
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="motorola",
            display_name="Motorola",
            vendors=("Motorola", "Motorola Mobility"),
            capabilities=("detect", "firmware_info", "fastboot_info"),
            description=(
                "Detección de dispositivos Motorola a partir de propiedades "
                "getprop y fuentes oficiales de firmware de consulta."
            ),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        manufacturer = str(properties.get("ro.product.manufacturer", "")).strip().lower()
        brand = str(properties.get("ro.product.brand", "")).strip().lower()
        model = str(properties.get("ro.product.model", "")).strip()
        device = str(properties.get("ro.product.device", "")).strip().lower()

        if manufacturer in ("motorola", "motorola mobility") or brand == "motorola":
            return True
        if model.startswith(("Moto", "moto", "MOTOROLA")) or device.startswith(("motorola", "moto", "devon", "dubai", "utah", "quebec", "nevada", "dublin")):
            return True
        return False

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        return (
            FirmwareSource(
                label="Soporte oficial Motorola",
                url="https://support-forum.motorola.com/",
                notes=(
                    "Portal oficial de soporte de Motorola con guías, controladores y "
                    "firmware de referencia. No descarga nada automáticamente desde este plugin."
                ),
            ),
            FirmwareSource(
                label="Imágenes de fábrica Motorola (referencia)",
                url="https://motorola-global-portal.custhelp.com/",
                notes=(
                    "Referencia de imagenes y actualizaciones oficiales de Motorola. "
                    "Los checksums no se inventan ni se almacenan en este plugin."
                ),
            ),
        )

    @property
    def partition_info(self) -> dict[str, str]:
        return {
            "modo_fastboot": (
                "Apagar el dispositivo. Mantener presionado Volumen abajo y encender "
                "hasta que aparezca el modo fastboot (bootloader)."
            ),
            "particiones_comunes": (
                "boot, system, vendor, vbmeta, dtbo, userdata. Varían según el modelo; "
                "consultar la imagen oficial correspondiente."
            ),
            "comando_ejemplo": (
                "fastboot flash <particion> <archivo.img> (solo referencia, no se ejecuta desde aquí)"
            ),
            "desbloqueo_bootloader": (
                "fastboot oem unlock (requiere el código de desbloqueo de Motorola y borra todos los datos)."
            ),
        }

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return (
            "Desbloquear el bootloader borra todos los datos del dispositivo.",
            "Obtener el código de desbloqueo desde el soporte oficial de Motorola.",
            "Flashing de firmware oficial puede afectar la garantía según la región.",
            "Este plugin solo consulta fuentes oficiales; no realiza descargas ni flasheo automático.",
        )


PLUGIN = MotorolaPlugin()
