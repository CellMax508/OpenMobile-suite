"""Pruebas del descubrimiento y detección de plugins de fabricante (ETAPA 7)."""

from __future__ import annotations

from pathlib import Path

import pytest

from openmobile.core.plugin import VendorPlugin
from openmobile.plugins.apple import ApplePlugin
from openmobile.plugins.manager import PluginManager
from openmobile.plugins.motorola import MotorolaPlugin
from openmobile.plugins.nothing import NothingPlugin
from openmobile.plugins.oneplus import OnePlusPlugin
from openmobile.plugins.oppo import OppoPlugin
from openmobile.plugins.pixel import PixelPlugin
from openmobile.plugins.samsung import SamsungPlugin
from openmobile.plugins.sony import SonyPlugin
from openmobile.plugins.xiaomi import XiaomiPlugin

PLUGIN_CODE = '''\
from openmobile.core.plugin import PluginMetadata, VendorPlugin


class FakePlugin(VendorPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="fake",
            display_name="Fake Vendor",
            vendors=("FakeCorp",),
            capabilities=("detect",),
        )


PLUGIN = FakePlugin()
'''

INVALID_CODE = "PLUGIN = object()\n"


def _write_package(tmp_path: Path, name: str, files: dict[str, str]) -> None:
    package = tmp_path / name
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    for filename, content in files.items():
        (package / filename).write_text(content, encoding="utf-8")


def test_discover_loads_valid_plugins_and_reports_invalid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_package(
        tmp_path,
        "fake_plugins_a",
        {"fake_vendor.py": PLUGIN_CODE, "invalid.py": INVALID_CODE},
    )
    monkeypatch.syspath_prepend(str(tmp_path))

    manager = PluginManager(package="fake_plugins_a")
    metadata = manager.discover()

    assert [item.plugin_id for item in metadata] == ["fake"]
    assert metadata[0].display_name == "Fake Vendor"
    assert len(manager.plugins) == 1
    assert any("fake_plugins_a.invalid" in error for error in manager.errors)


def test_discover_reports_module_without_plugin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_package(tmp_path, "fake_plugins_b", {"empty.py": "VALUE = 1\n"})
    monkeypatch.syspath_prepend(str(tmp_path))

    manager = PluginManager(package="fake_plugins_b")

    assert manager.discover() == ()
    assert any("no exporta PLUGIN" in error for error in manager.errors)


def test_discover_continues_when_plugin_import_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_package(
        tmp_path,
        "fake_plugins_c",
        {"boom.py": "raise RuntimeError('boom')\n"},
    )
    monkeypatch.syspath_prepend(str(tmp_path))

    manager = PluginManager(package="fake_plugins_c")

    assert manager.discover() == ()
    assert any("Error al importar" in error for error in manager.errors)


# ------------------------------------------------------------------
# ETAPA 7: plugins reales (9 fabricantes: Pixel, Motorola, Samsung,
# Xiaomi, OnePlus, OPPO, Sony, Nothing, Apple/iPhone)
# ------------------------------------------------------------------

ALL_PLUGIN_IDS = {
    "google-pixel",
    "motorola",
    "samsung",
    "xiaomi",
    "oneplus",
    "oppo",
    "sony",
    "nothing",
    "apple",
}


def test_default_package_discovers_all_plugins() -> None:
    manager = PluginManager()
    metadata = manager.discover()

    ids = [item.plugin_id for item in metadata]
    for plugin_id in ALL_PLUGIN_IDS:
        assert plugin_id in ids, f"Falta el plugin {plugin_id!r}"
    assert len(ids) == len(ALL_PLUGIN_IDS), f"Esperaba {len(ALL_PLUGIN_IDS)} plugins, obtuvo {len(ids)}"
    assert manager.errors == ()


def test_pixel_plugin_metadata_and_detection() -> None:
    plugin = PixelPlugin()
    metadata = plugin.metadata

    assert metadata.plugin_id == "google-pixel"
    assert metadata.display_name == "Google Pixel"
    assert "Google" in metadata.vendors
    assert "detect" in metadata.capabilities
    assert metadata.description

    # Pixel real
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Google",
            "ro.product.model": "Pixel 8",
            "ro.product.brand": "google",
            "ro.product.device": "shiba",
            "ro.build.version.release": "14",
        }
    ) is True
    # Otro Pixel (marca Google sin modelo Pixel explícito)
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Google",
            "ro.product.brand": "google",
        }
    ) is True
    # No es Pixel
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Motorola",
            "ro.product.model": "moto g14",
            "ro.product.brand": "motorola",
        }
    ) is False
    assert plugin.detect({}) is False


def test_motorola_plugin_metadata_and_detection() -> None:
    plugin = MotorolaPlugin()
    metadata = plugin.metadata

    assert metadata.plugin_id == "motorola"
    assert metadata.display_name == "Motorola"
    assert "Motorola" in metadata.vendors
    assert "detect" in metadata.capabilities
    assert metadata.description

    # Motorola real
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Motorola",
            "ro.product.model": "moto g14",
            "ro.product.brand": "motorola",
            "ro.product.device": "devon",
            "ro.build.version.release": "13",
        }
    ) is True
    # Otro Motorola
    assert plugin.detect(
        {
            "ro.product.manufacturer": "motorola",
            "ro.product.brand": "motorola",
        }
    ) is True
    # No es Motorola
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Google",
            "ro.product.model": "Pixel 8",
            "ro.product.brand": "google",
        }
    ) is False
    assert plugin.detect({}) is False


def test_samsung_plugin_metadata_and_detection() -> None:
    plugin = SamsungPlugin()
    metadata = plugin.metadata

    assert metadata.plugin_id == "samsung"
    assert metadata.display_name == "Samsung Galaxy"
    assert "Samsung" in metadata.vendors
    assert "detect" in metadata.capabilities
    assert metadata.description

    # Samsung real (modelo Galaxy)
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Samsung",
            "ro.product.model": "Galaxy S21",
            "ro.product.brand": "samsung",
            "ro.product.device": "galaxys21",
            "ro.build.version.release": "13",
        }
    ) is True
    # Otro Samsung (SM- modelo)
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Samsung",
            "ro.product.model": "SM-G991B",
            "ro.product.brand": "samsung",
        }
    ) is True
    # No es Samsung
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Google",
            "ro.product.model": "Pixel 8",
            "ro.product.brand": "google",
        }
    ) is False
    assert plugin.detect({}) is False


def test_xiaomi_plugin_metadata_and_detection() -> None:
    plugin = XiaomiPlugin()
    metadata = plugin.metadata

    assert metadata.plugin_id == "xiaomi"
    assert metadata.display_name == "Xiaomi / Redmi / POCO"
    assert "Xiaomi" in metadata.vendors
    assert "detect" in metadata.capabilities
    assert metadata.description

    # Xiaomi real
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Xiaomi",
            "ro.product.model": "Redmi Note 12",
            "ro.product.brand": "Redmi",
            "ro.product.device": "tapier",
            "ro.build.version.release": "13",
        }
    ) is True
    # Otro Xiaomi (marca poco)
    assert plugin.detect(
        {
            "ro.product.manufacturer": "POCO",
            "ro.product.brand": "POCO",
        }
    ) is True
    # No es Xiaomi
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Google",
            "ro.product.model": "Pixel 8",
            "ro.product.brand": "google",
        }
    ) is False
    assert plugin.detect({}) is False


def test_oneplus_plugin_metadata_and_detection() -> None:
    plugin = OnePlusPlugin()
    metadata = plugin.metadata

    assert metadata.plugin_id == "oneplus"
    assert metadata.display_name == "OnePlus"
    assert "OnePlus" in metadata.vendors
    assert "detect" in metadata.capabilities
    assert metadata.description

    # OnePlus real
    assert plugin.detect(
        {
            "ro.product.manufacturer": "OnePlus",
            "ro.product.model": "OnePlus 11",
            "ro.product.brand": "OnePlus",
            "ro.product.device": "oneplus11",
            "ro.build.version.release": "13",
        }
    ) is True
    # No es OnePlus
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Google",
            "ro.product.model": "Pixel 8",
            "ro.product.brand": "google",
        }
    ) is False
    assert plugin.detect({}) is False


def test_oppo_plugin_metadata_and_detection() -> None:
    plugin = OppoPlugin()
    metadata = plugin.metadata

    assert metadata.plugin_id == "oppo"
    assert metadata.display_name == "OPPO / realme"
    assert "OPPO" in metadata.vendors or "realme" in metadata.vendors
    assert "detect" in metadata.capabilities
    assert metadata.description

    # OPPO real
    assert plugin.detect(
        {
            "ro.product.manufacturer": "OPPO",
            "ro.product.model": "OPPO Reno10",
            "ro.product.brand": "OPPO",
            "ro.product.device": "oppo10",
            "ro.build.version.release": "13",
        }
    ) is True
    # realme real
    assert plugin.detect(
        {
            "ro.product.manufacturer": "realme",
            "ro.product.model": "realme 11",
            "ro.product.brand": "realme",
        }
    ) is True
    # No es OPPO ni realme
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Google",
            "ro.product.model": "Pixel 8",
            "ro.product.brand": "google",
        }
    ) is False
    assert plugin.detect({}) is False


def test_sony_plugin_metadata_and_detection() -> None:
    plugin = SonyPlugin()
    metadata = plugin.metadata

    assert metadata.plugin_id == "sony"
    assert metadata.display_name == "Sony Xperia"
    assert "Sony" in metadata.vendors
    assert "detect" in metadata.capabilities
    assert metadata.description

    # Sony real
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Sony",
            "ro.product.model": "Xperia 1 V",
            "ro.product.brand": "Sony",
            "ro.product.device": "xperia1v",
            "ro.build.version.release": "13",
        }
    ) is True
    # No es Sony
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Google",
            "ro.product.model": "Pixel 8",
            "ro.product.brand": "google",
        }
    ) is False
    assert plugin.detect({}) is False


def test_nothing_plugin_metadata_and_detection() -> None:
    plugin = NothingPlugin()
    metadata = plugin.metadata

    assert metadata.plugin_id == "nothing"
    assert metadata.display_name == "Nothing Phone"
    assert "Nothing" in metadata.vendors
    assert "detect" in metadata.capabilities
    assert metadata.description

    # Nothing Phone real (modelo Phone (1))
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Nothing",
            "ro.product.model": "Phone (1)",
            "ro.product.brand": "Nothing",
            "ro.product.device": "spacewar",
            "ro.build.version.release": "13",
        }
    ) is True
    # Nothing Phone (2a) por codename pacman
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Nothing",
            "ro.product.device": "pacman",
        }
    ) is True
    # No es Nothing
    assert plugin.detect(
        {
            "ro.product.manufacturer": "Google",
            "ro.product.model": "Pixel 8",
            "ro.product.brand": "google",
        }
    ) is False
    assert plugin.detect({}) is False


def test_apple_plugin_metadata_and_detection() -> None:
    plugin = ApplePlugin()
    metadata = plugin.metadata

    assert metadata.plugin_id == "apple"
    assert metadata.display_name == "Apple / iPhone"
    assert "Apple" in metadata.vendors
    assert "detect_usb" in metadata.capabilities
    assert "detect" not in metadata.capabilities
    assert "firmware_info" in metadata.capabilities
    assert "restore_guide" in metadata.capabilities
    assert metadata.description

    # Detección por usb.vendor_id con VID Apple 05ac (variantes).
    assert plugin.detect({"usb.vendor_id": "05ac"}) is True
    assert plugin.detect({"usb.vendor_id": "0x05ac"}) is True
    assert plugin.detect({"usb.vendor_id": "05AC"}) is True

    # Detección por combo "usb.vendor_id:usb.product_id" con VID Apple.
    assert plugin.detect({"usb.vendor_id:usb.product_id": "05ac:12a8"}) is True

    # Detección por getprop: fabricante Apple.
    assert plugin.detect({"ro.product.manufacturer": "Apple"}) is True
    assert plugin.detect({"ro.product.brand": "Apple"}) is True

    # No es Apple (otros fabricantes Android).
    assert plugin.detect({"ro.product.manufacturer": "Samsung"}) is False
    assert plugin.detect({"ro.product.manufacturer": "Xiaomi"}) is False
    assert plugin.detect({"ro.product.manufacturer": "Motorola"}) is False
    assert plugin.detect({"ro.product.manufacturer": "Google", "ro.product.model": "Pixel 8"}) is False
    assert plugin.detect({}) is False


def test_plugins_have_firmware_sources_and_notices() -> None:
    plugins = (
        PixelPlugin(),
        MotorolaPlugin(),
        SamsungPlugin(),
        XiaomiPlugin(),
        OnePlusPlugin(),
        OppoPlugin(),
        SonyPlugin(),
        NothingPlugin(),
        ApplePlugin(),
    )
    for plugin in plugins:
        assert isinstance(plugin, VendorPlugin)
        sources = plugin.firmware_sources
        assert len(sources) >= 1, f"{plugin.metadata.plugin_id} sin firmware_sources"
        for source in sources:
            assert source.url.startswith("http://") or source.url.startswith("https://")
            assert source.label
        notices = plugin.manufacturer_notices
        assert len(notices) >= 1, f"{plugin.metadata.plugin_id} sin manufacturer_notices"
        assert all(isinstance(n, str) and n for n in notices)


def test_plugins_have_partition_info() -> None:
    plugins = (
        PixelPlugin(),
        MotorolaPlugin(),
        SamsungPlugin(),
        XiaomiPlugin(),
        OnePlusPlugin(),
        OppoPlugin(),
        SonyPlugin(),
        NothingPlugin(),
        ApplePlugin(),
    )
    for plugin in plugins:
        info = plugin.partition_info
        assert isinstance(info, dict)
        assert info, f"{plugin.metadata.plugin_id} sin partition_info"
        assert any("http" not in str(v) for v in info.values())


def test_plugins_are_vendor_plugin_instances() -> None:
    manager = PluginManager()
    manager.discover()
    for plugin in manager.plugins:
        assert isinstance(plugin, VendorPlugin)
        assert plugin.metadata.plugin_id in ALL_PLUGIN_IDS
