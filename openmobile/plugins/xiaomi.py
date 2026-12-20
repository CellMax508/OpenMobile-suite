"""Plugin de fabricante: Xiaomi / Redmi / POCO."""

from __future__ import annotations

from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin


class XiaomiPlugin(VendorPlugin):
    """Detección y fuentes oficiales de firmware para dispositivos Xiaomi, Redmi y POCO.

    La detección se basa exclusivamente en propiedades tipo getprop
    (ro.product.manufacturer, ro.product.model, ro.build.version.release...),
    sin ejecutar ningún comando de hardware.
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="xiaomi",
            display_name="Xiaomi / Redmi / POCO",
            vendors=("Xiaomi",),
            capabilities=("detect", "firmware_info", "fastboot_info"),
            description=(
                "Detección de dispositivos Xiaomi, Redmi y POCO a partir de propiedades "
                "getprop y fuentes oficiales de firmware (Xiaomi / Mi Unlock Tool) de consulta."
            ),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        manufacturer = str(properties.get("ro.product.manufacturer", "")).strip().lower()
        brand = str(properties.get("ro.product.brand", "")).strip().lower()
        model = str(properties.get("ro.product.model", "")).strip()
        device = str(properties.get("ro.product.device", "")).strip().lower()

        if manufacturer in ("xiaomi", "redmi", "poco") or brand in ("xiaomi", "redmi", "poco"):
            return True
        if model.startswith(("Mi ", "Redmi", "POCO", "Redmi Note", "Redmi K", "Xiaomi")):
            return True
        if device.startswith(("xiaomi", "redmi", "poco", "mi-")):
            return True
        return False

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        return (
            FirmwareSource(
                label="Xiaomi Mi Unlock Tool (oficial)",
                url="https://www.miui.com/unlock.html",
                notes=(
                    "Herramienta oficial de Xiaomi para desbloquear el bootloader. "
                    "Requiere cuenta Mi y periodo de espera; borra todos los datos. "
                    "Solo URL de consulta; este plugin no ejecuta descargas."
                ),
            ),
            FirmwareSource(
                label="Soporte oficial Xiaomi",
                url="https://www.xiaomi.com/support.html",
                notes=(
                    "Portal oficial de soporte de Xiaomi con guías, controladores y "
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
                "boot, system, vendor, vbmeta, super, dtbo. Varían según el modelo; "
                "consultar la imagen oficial correspondiente."
            ),
            "comando_ejemplo": (
                "fastboot flash <particion> <archivo.img> (solo referencia, no se ejecuta desde aquí)"
            ),
            "desbloqueo_bootloader": (
                "fastboot flashing unlock tras Mi Unlock (requiere cuenta Mi + espera y borra todos los datos)."
            ),
        }

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return (
            "El desbloqueo del bootloader borra todos los datos del dispositivo.",
            "Mi Unlock requiere cuenta de Xiaomi y un periodo de espera antes de permitir el desbloqueo.",
            "Flashing de firmware oficial puede afectar la garantía según la región.",
            "Este plugin solo consulta fuentes oficiales; no realiza descargas ni flasheo automático.",
        )


PLUGIN = XiaomiPlugin()
