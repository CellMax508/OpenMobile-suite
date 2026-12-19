"""Plugin de fabricante: Pixel (Google)."""

from __future__ import annotations

from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin


class PixelPlugin(VendorPlugin):
    """Detección y fuentes oficiales de firmware para dispositivos Google Pixel.

    La detección se basa exclusivamente en propiedades tipo getprop
    (ro.product.manufacturer, ro.product.model, ro.build.version.release...),
    sin ejecutar ningún comando de hardware.
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="google-pixel",
            display_name="Google Pixel",
            vendors=("Google",),
            capabilities=("detect", "firmware_info", "fastboot_info"),
            description=(
                "Detección de dispositivos Google Pixel a partir de propiedades "
                "getprop y fuentes oficiales de firmware (Android Flash Tool / "
                "imágenes de fábrica) de consulta."
            ),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        manufacturer = str(properties.get("ro.product.manufacturer", "")).strip().lower()
        model = str(properties.get("ro.product.model", "")).strip()
        brand = str(properties.get("ro.product.brand", "")).strip().lower()
        device = str(properties.get("ro.product.device", "")).strip().lower()

        if manufacturer == "google" or brand == "google":
            return True
        if model.startswith("Pixel") or device.startswith(("walleye", "taimen", "blueline", "crosshatch", "sargo", "bonito", "coral", "flame", "redfin", "bramble", "barbet", "oriole", "raven", "bluejay", "panther", "tangor", "felix", "shiba", "akita", "husky", "zuma", "t5pro")):
            return True
        return False

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        return (
            FirmwareSource(
                label="Android Flash Tool (Google)",
                url="https://flash.android.com/",
                notes=(
                    "Herramienta oficial de Google para flashear imágenes de fábrica "
                    "en dispositivos Pixel desde el navegador (WebUSB). No descarga "
                    "nada automáticamente desde este plugin."
                ),
            ),
            FirmwareSource(
                label="Imágenes de fábrica para Google Pixel",
                url="https://developers.google.com/android/images",
                notes=(
                    "Página oficial de Google con las imágenes de fábrica y los "
                    "checksums SHA-256 de cada versión y modelo de Pixel. Los "
                    "checksums se verifican manualmente; este plugin no los inventa "
                    "ni los descarga."
                ),
            ),
        )

    @property
    def partition_info(self) -> dict[str, str]:
        return {
            "modo_fastboot": (
                "Volver al bootloader: apagar el dispositivo, mantener presionado "
                "Volumen abajo y encender hasta que aparezca el menú del bootloader."
            ),
            "particiones_comunes": (
                "bootloader, radio, boot, system, vendor, vbmeta, userdata. "
                "Varían según el modelo de Pixel; consultar la imagen de fábrica."
            ),
            "comando_ejemplo": (
                "fastboot flash <particion> <archivo.img> (solo referencia, no se ejecuta desde aquí)"
            ),
            "desbloqueo_bootloader": (
                "fastboot flashing unlock (requiere desbloqueo de OEM activado en "
                "Opciones de desarrollador y borra todos los datos del dispositivo)."
            ),
        }

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return (
            "El desbloqueo del bootloader borra todos los datos del dispositivo.",
            "Flashing de imágenes oficiales puede anular la garantía en algunas regiones.",
            "Verificar el checksum SHA-256 de cada imagen antes de flashear (Google lo publica en su sitio oficial).",
            "Este plugin solo consulta fuentes oficiales; no realiza descargas ni flasheo automático.",
        )


PLUGIN = PixelPlugin()
