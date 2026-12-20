"""Plugin de fabricante: Samsung Galaxy."""

from __future__ import annotations

from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin


class SamsungPlugin(VendorPlugin):
    """Detección y fuentes oficiales de firmware para dispositivos Samsung Galaxy.

    La detección se basa exclusivamente en propiedades tipo getprop
    (ro.product.manufacturer, ro.product.model, ro.build.version.release...),
    sin ejecutar ningún comando de hardware.
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="samsung",
            display_name="Samsung Galaxy",
            vendors=("Samsung", "Samsung Electronics"),
            capabilities=("detect", "firmware_info", "fastboot_info"),
            description=(
                "Detección de dispositivos Samsung Galaxy a partir de propiedades "
                "getprop y fuentes oficiales de firmware (Samsung / Smart Switch) de consulta."
            ),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        manufacturer = str(properties.get("ro.product.manufacturer", "")).strip().lower()
        brand = str(properties.get("ro.product.brand", "")).strip().lower()
        model = str(properties.get("ro.product.model", "")).strip()
        device = str(properties.get("ro.product.device", "")).strip().lower()

        if manufacturer == "samsung" or brand == "samsung":
            return True
        if model.startswith(("Galaxy", "galaxy", "GALAXY", "SM-")):
            return True
        if device.startswith(("samsung", "galaxy", "sm-")):
            return True
        return False

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        return (
            FirmwareSource(
                label="Samsung Smart Switch (firmware oficial)",
                url="https://www.samsung.com/us/smart-switch/",
                notes=(
                    "Herramienta oficial de Samsung para actualizar y restaurar el "
                    "firmware de dispositivos Galaxy. Solo URL de consulta; este plugin "
                    "no ejecuta descargas ni flasheo."
                ),
            ),
            FirmwareSource(
                label="Soporte oficial Samsung",
                url="https://support.samsung.com/",
                notes=(
                    "Portal oficial de soporte de Samsung con guías, controladores y "
                    "firmware de referencia. No descarga nada automáticamente desde este plugin."
                ),
            ),
        )

    @property
    def partition_info(self) -> dict[str, str]:
        return {
            "modo_download": (
                "Apagar el dispositivo. Mantener presionado Volumen abajo + Volumen arriba y "
                "conectar el cable USB hasta que aparezca el modo Odin / Download mode."
            ),
            "particiones_comunes": (
                "AP (Android), BL (bootloader), CP (modem), CSC (consumidor). "
                "Varían según el modelo de Galaxy; consultar el firmware oficial correspondiente."
            ),
            "comando_ejemplo": (
                "Odin: seleccionar AP/BL/CP/CSC y pulsar Start (solo referencia, no se ejecuta desde aquí)"
            ),
            "desbloqueo_bootloader": (
                "Odin / fastboot flashing unlock (requiere desbloqueo de OEM activado y borra todos los datos)."
            ),
        }

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return (
            "Desbloquear el bootloader borra todos los datos del dispositivo.",
            "Knox puede activarse al flashear firmware no oficial; consultar el soporte de Samsung.",
            "Usar solo firmware oficial de Samsung o Smart Switch; este plugin no descarga ni flashea.",
            "El modo Download (Odin) se ingresa con Volumen abajo + Volumen arriba + USB.",
        )


PLUGIN = SamsungPlugin()
