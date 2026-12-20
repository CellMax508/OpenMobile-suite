"""Plugin de fabricante: Sony Xperia."""

from __future__ import annotations

from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin


class SonyPlugin(VendorPlugin):
    """Detección y fuentes oficiales de firmware para dispositivos Sony Xperia.

    La detección se basa exclusivamente en propiedades tipo getprop
    (ro.product.manufacturer, ro.product.model, ro.build.version.release...),
    sin ejecutar ningún comando de hardware.
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="sony",
            display_name="Sony Xperia",
            vendors=("Sony",),
            capabilities=("detect", "firmware_info", "fastboot_info"),
            description=(
                "Detección de dispositivos Sony Xperia a partir de propiedades "
                "getprop y fuentes oficiales de firmware (Sony / Xperia Companion) de consulta."
            ),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        manufacturer = str(properties.get("ro.product.manufacturer", "")).strip().lower()
        brand = str(properties.get("ro.product.brand", "")).strip().lower()
        model = str(properties.get("ro.product.model", "")).strip()
        device = str(properties.get("ro.product.device", "")).strip().lower()

        if manufacturer == "sony" or brand == "sony":
            return True
        if model.startswith(("Xperia", "XPERIA")):
            return True
        if device.startswith(("sony", "xperia")):
            return True
        return False

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        return (
            FirmwareSource(
                label="Sony Xperia Companion (firmware oficial)",
                url="https://www.sony.com/electronics/support/xperia-companion",
                notes=(
                    "Herramienta oficial de Sony para actualizar y restaurar el firmware de Xperia. "
                    "Solo URL de consulta; este plugin no ejecuta descargas ni flasheo."
                ),
            ),
            FirmwareSource(
                label="Soporte oficial Sony Xperia",
                url="https://www.sony.com/electronics/support/mobile-phones",
                notes=(
                    "Portal oficial de soporte de Sony con guías, controladores y "
                    "firmware de referencia para Xperia. No descarga nada automáticamente desde este plugin."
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
                "boot, dtbo, vbmeta, super. Varían según el modelo de Xperia; "
                "consultar la imagen oficial correspondiente."
            ),
            "comando_ejemplo": (
                "fastboot flash <particion> <archivo.img> (solo referencia, no se ejecuta desde aquí)"
            ),
            "desbloqueo_bootloader": (
                "fastboot flashing unlock (requiere desbloqueo de OEM activado y borra todos los datos)."
            ),
        }

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return (
            "El desbloqueo del bootloader borra todos los datos del dispositivo.",
            "Sony proporciona una herramienta oficial de desbloqueo de bootloader para ciertos modelos Xperia.",
            "Flashing de firmware oficial puede anular la garantía en algunas regiones.",
            "Este plugin solo consulta fuentes oficiales; no realiza descargas ni flasheo automático.",
        )


PLUGIN = SonyPlugin()
