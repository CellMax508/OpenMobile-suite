"""Plugin de fabricante: Apple / iPhone.

La detección se basa en propiedades tipo getprop (ro.product.manufacturer /
ro.product.brand == "apple") y en el Vendor ID USB de Apple (05ac), sin
ejecutar ningún comando de hardware. El iPhone no expone getprop ni admite
herramientas de Android (ADB / fastboot); el plugin solo ofrece detección por
USB y guía informativa de restauración con software oficial de Apple.
"""

from __future__ import annotations

from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin
from openmobile.core.vendors import normalize_vendor_id

APPLE_VENDOR_ID = "05ac"


class ApplePlugin(VendorPlugin):
    """Detección y fuentes oficiales para dispositivos Apple (iPhone).

    La detección se basa en propiedades getprop (fabricante/marca Apple) y en
    el VID USB de Apple (05ac), posiblemente con PID (formato
    "usb.vendor_id:usb.product_id"). No ejecuta comandos de hardware.
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="apple",
            display_name="Apple / iPhone",
            vendors=("Apple",),
            capabilities=("detect_usb", "firmware_info", "restore_guide"),
            description=(
                "Detección de iPhone por VID USB de Apple (05ac) y propiedades "
                "getprop. Guía oficial de restauración con Finder (macOS) o "
                "Apple Devices (Windows). Sin descargas ni flasheo desde el plugin."
            ),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        """Detecta Apple por getprop o por VID USB 05ac.

        ``properties`` puede incluir claves getprop (ro.product.manufacturer,
        ro.product.brand) y claves USB (usb.vendor_id, usb.product_id o la
        combinada "usb.vendor_id:usb.product_id").
        """
        # Detección por getprop (fabricante o marca Apple).
        manufacturer = str(properties.get("ro.product.manufacturer", "")).strip().lower()
        brand = str(properties.get("ro.product.brand", "")).strip().lower()
        if manufacturer == "apple" or brand == "apple":
            return True

        # Detección por usb.vendor_id (con o sin 0x, zfill a 4 dígitos).
        usb_vendor_id = str(properties.get("usb.vendor_id", "")).strip()
        if usb_vendor_id:
            normalized = normalize_vendor_id(usb_vendor_id)
            if normalized == APPLE_VENDOR_ID:
                return True

        # Detección por "usb.vendor_id:usb.product_id" donde el VID sea 05ac.
        combo = str(properties.get("usb.vendor_id:usb.product_id", "")).strip()
        if combo:
            vid_part = combo.split(":", 1)[0].strip()
            normalized = normalize_vendor_id(vid_part)
            if normalized == APPLE_VENDOR_ID:
                return True

        return False

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        return (
            FirmwareSource(
                label="Soporte oficial Apple — iPhone",
                url="https://support.apple.com/iphone",
                notes=(
                    "Página oficial de soporte de Apple para iPhone. Solo URL de "
                    "consulta; este plugin no descarga ni restaura nada."
                ),
            ),
            FirmwareSource(
                label="Restaurar iPhone con Finder o Apple Devices",
                url="https://support.apple.com/",
                notes=(
                    "Soporte oficial de Apple para restaurar/actualizar iPhone con "
                    "Finder (macOS) o Apple Devices (Windows). URL de consulta; este "
                    "plugin no ejecuta descargas ni flasheo."
                ),
            ),
            FirmwareSource(
                label="Modo recuperación y modo DFU (Apple)",
                url="https://support.apple.com/",
                notes=(
                    "Información oficial de Apple sobre modo de recuperación y modo "
                    "DFU de iPhone. Solo URL de consulta; este plugin no inventa "
                    "checksums, IPSW ni URLs de descarga directa."
                ),
            ),
        )

    @property
    def partition_info(self) -> dict[str, str]:
        return {
            "modo_recovery": (
                "Conectar el iPhone a un ordenador. Entrar en modo de recuperación "
                "según el modelo (botones laterales + encendido) hasta que Finder o "
                "Apple Devices ofrezca restaurar o actualizar."
            ),
            "modo_dfu": (
                "Modo DFU: conectar el iPhone, apagar, mantener el botón lateral 3 "
                "segundos, añadir Volumen abajo 10 segundos, soltar el lateral y "
                "mantener Volumen abajo hasta que el ordenador detecte el iPhone "
                "(pantalla negra)."
            ),
            "restauracion": (
                "Solo con Finder (macOS) o Apple Devices (Windows) usando firmware "
                "oficial de Apple; no usar fastboot/ADB."
            ),
            "desbloqueo_bootloader": (
                "No disponible: Apple no permite desbloqueo genérico de bootloader; "
                "no aplica fastboot flashing unlock."
            ),
        }

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return (
            "No usar herramientas de Android (ADB, fastboot) en iPhone: iPhone no "
            "expone getprop ni admite flasheo Android.",
            "Restaurar o actualizar solo con software oficial de Apple (Finder en "
            "macOS o Apple Devices en Windows).",
            "El firmware solo debe obtenerse de Apple (soporte oficial); este plugin "
            "no descarga ni restaura nada.",
            "Una restauración puede borrar todos los datos del iPhone; hacer copia de "
            "seguridad primero.",
            "Este plugin no ofrece soporte de flasheo para iPhones: solo detección por "
            "USB y guía informativa.",
        )


PLUGIN = ApplePlugin()
