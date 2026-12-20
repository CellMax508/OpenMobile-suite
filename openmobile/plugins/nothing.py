"""Plugin de fabricante: Nothing Phone."""

from __future__ import annotations

from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin


class NothingPlugin(VendorPlugin):
    """Detección y fuentes oficiales de firmware para dispositivos Nothing Phone.

    La detección se basa exclusivamente en propiedades tipo getprop
    (ro.product.manufacturer, ro.product.model, ro.build.version.release...),
    sin ejecutar ningún comando de hardware.
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="nothing",
            display_name="Nothing Phone",
            vendors=("Nothing",),
            capabilities=("detect", "firmware_info", "fastboot_info"),
            description=(
                "Detección de dispositivos Nothing Phone a partir de propiedades "
                "getprop y fuentes oficiales de firmware de consulta."
            ),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        manufacturer = str(properties.get("ro.product.manufacturer", "")).strip().lower()
        brand = str(properties.get("ro.product.brand", "")).strip().lower()
        model = str(properties.get("ro.product.model", "")).strip()
        device = str(properties.get("ro.product.device", "")).strip().lower()

        if manufacturer == "nothing" or brand == "nothing":
            return True
        if model.startswith(("Phone (1)", "Phone (2)", "Phone (2a)", "Phone (3)")):
            return True
        if device.startswith(("spacewar", "pong", "pacman", "tetris")):
            return True
        return False

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        return (
            FirmwareSource(
                label="Soporte oficial Nothing",
                url="https://nothing.tech/support",
                notes=(
                    "Portal oficial de soporte de Nothing con guías, controladores y "
                    "firmware de referencia para Nothing Phone. No descarga nada automáticamente desde este plugin."
                ),
            ),
            FirmwareSource(
                label="Nothing OS / firmware oficial",
                url="https://nothing.tech/",
                notes=(
                    "Sitio oficial de Nothing con información sobre Nothing OS y actualizaciones. "
                    "Solo URL de consulta; este plugin no ejecuta descargas ni flasheo."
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
                "boot, dtbo, vbmeta, super. Varían según el modelo de Nothing Phone; "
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
            "Nothing Phone (1)/(2)/(2a)/(3) usan codenames spacewar, pong, pacman y tetris respectivamente.",
            "Flashing de firmware oficial puede anular la garantía en algunas regiones.",
            "Este plugin solo consulta fuentes oficiales; no realiza descargas ni flasheo automático.",
        )


PLUGIN = NothingPlugin()
