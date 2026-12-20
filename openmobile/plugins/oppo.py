"""Plugin de fabricante: OPPO / realme."""

from __future__ import annotations

from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin


class OppoPlugin(VendorPlugin):
    """Detección y fuentes oficiales de firmware para dispositivos OPPO y realme.

    La detección se basa exclusivamente en propiedades tipo getprop
    (ro.product.manufacturer, ro.product.model, ro.build.version.release...),
    sin ejecutar ningún comando de hardware.
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="oppo",
            display_name="OPPO / realme",
            vendors=("OPPO", "realme"),
            capabilities=("detect", "firmware_info", "fastboot_info"),
            description=(
                "Detección de dispositivos OPPO y realme a partir de propiedades "
                "getprop y fuentes oficiales de firmware de consulta."
            ),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        manufacturer = str(properties.get("ro.product.manufacturer", "")).strip().lower()
        brand = str(properties.get("ro.product.brand", "")).strip().lower()
        model = str(properties.get("ro.product.model", "")).strip()
        device = str(properties.get("ro.product.device", "")).strip().lower()

        if manufacturer in ("oppo", "realme") or brand in ("oppo", "realme"):
            return True
        if model.startswith(("OPPO", "oppo", "realme", "realme ")):
            return True
        if device.startswith(("oppo", "realme")):
            return True
        return False

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        return (
            FirmwareSource(
                label="Soporte oficial OPPO",
                url="https://www.oppo.com/support/",
                notes=(
                    "Portal oficial de soporte de OPPO con guías, controladores y "
                    "firmware de referencia. No descarga nada automáticamente desde este plugin."
                ),
            ),
            FirmwareSource(
                label="Soporte oficial realme",
                url="https://www.realme.com/support",
                notes=(
                    "Portal oficial de soporte de realme con guías, controladores y "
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
                "boot, system, vendor, vbmeta, super. Varían según el modelo; "
                "consultar la imagen oficial correspondiente."
            ),
            "comando_ejemplo": (
                "fastboot flash <particion> <archivo.img> (solo referencia, no se ejecuta desde aquí)"
            ),
            "desbloqueo_bootloader": (
                "DeepTesting / fastboot flashing unlock (requiere activación de depuración y borra todos los datos)."
            ),
        }

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return (
            "El desbloqueo del bootloader borra todos los datos del dispositivo.",
            "OPPO/realme puede requerir la app DeepTesting para obtener el permiso de desbloqueo.",
            "Flashing de firmware oficial puede afectar la garantía según la región.",
            "Este plugin solo consulta fuentes oficiales; no realiza descargas ni flasheo automático.",
        )


PLUGIN = OppoPlugin()
