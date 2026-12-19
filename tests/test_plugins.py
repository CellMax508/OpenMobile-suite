"""Pruebas del descubrimiento y detección de plugins de fabricante (ETAPA 7)."""

from __future__ import annotations

from pathlib import Path

import pytest

from openmobile.core.plugin import VendorPlugin
from openmobile.plugins.manager import PluginManager
from openmobile.plugins.motorola import MotorolaPlugin
from openmobile.plugins.pixel import PixelPlugin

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
# ETAPA 7: plugins reales (Pixel y Motorola)
# ------------------------------------------------------------------


def test_default_package_discovers_pixel_and_motorola() -> None:
    manager = PluginManager()
    metadata = manager.discover()

    ids = [item.plugin_id for item in metadata]
    assert "google-pixel" in ids
    assert "motorola" in ids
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


def test_plugins_have_firmware_sources_and_notices() -> None:
    for plugin in (PixelPlugin(), MotorolaPlugin()):
        assert isinstance(plugin, VendorPlugin)
        sources = plugin.firmware_sources
        assert len(sources) >= 1
        for source in sources:
            assert source.url.startswith("http://") or source.url.startswith("https://")
            assert source.label
        notices = plugin.manufacturer_notices
        assert len(notices) >= 1
        assert all(isinstance(n, str) and n for n in notices)


def test_plugins_are_vendor_plugin_instances() -> None:
    manager = PluginManager()
    manager.discover()
    for plugin in manager.plugins:
        assert isinstance(plugin, VendorPlugin)
        assert plugin.metadata.plugin_id in {"google-pixel", "motorola"}
