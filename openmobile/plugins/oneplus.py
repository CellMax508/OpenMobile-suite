"""Plugin de fabricante: OnePlus."""

from __future__ import annotations

from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin


class OnePlusPlugin(VendorPlugin):
    """Detección y fuentes oficiales de firmware para dispositivos OnePlus.

    La detección se basa exclusivamente en propiedades tipo getprop
    (ro.product.manufacturer, ro.product.model, ro.build.version.release...),
    sin ejecutar ningún comando de hardware.
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="oneplus",
            display_name="OnePlus",
            vendors=("OnePlus",),
            capabilities=("detect", "firmware_info", "fastboot_info"),
            description=(
                "Detección de dispositivos OnePlus a partir de propiedades "
                "getprop y fuentes oficiales de firmware (OxygenOS) de consulta."
            ),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        manufacturer = str(properties.get("ro.product.manufacturer", "")).strip().lower()
        brand = str(properties.get("ro.product.brand", "")).strip().lower()
        model = str(properties.get("ro.product.model", "")).strip()
        device = str(properties.get("ro.product.device", "")).strip().lower()

        if manufacturer == "oneplus" or brand == "oneplus":
            return True
        if model.startswith(("OnePlus", "ONEPLUS")):
            return True
        if device.startswith(("oneplus",)):
            return True
        return False

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        return (
            FirmwareSource(
                label="OnePlus OxygenOS / firmware oficial",
                url="https://www.oneplus.com/support",
                notes=(
                    "Soporte oficial de OnePlus con descargas de firmware y guías "
                    "para dispositivos OnePlus. Solo URL de consulta; este plugin "
                    "no ejecuta descargas ni flasheo."
                ),
            ),
            FirmwareSource(
                label="Soporte global OnePlus",
                url="https://www.oneplus.com/global/support",
                notes=(
                    "Portal oficial de soporte global de OnePlus con guías, controladores y "
                    "firmware de referencia. No descarga nada automáticamente desde este plugin."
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
                "boot, dtbo, vbmeta, super. Varían según el modelo; consultar la imagen oficial."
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
            "OnePlus requiere desbloqueo de OEM en Opciones de desarrollador antes de fastboot flashing unlock.",
            "Flashing de firmware oficial puede anular la garantía en algunas regiones.",
            "Este plugin solo consulta fuentes oficiales; no realiza descargas ni flasheo automático.",
        )


PLUGIN = OnePlusPlugin()
