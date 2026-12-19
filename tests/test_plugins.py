"""Pruebas del descubrimiento de plugins (ETAPA 2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from openmobile.plugins.manager import PluginManager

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


def test_default_package_has_no_vendor_plugins() -> None:
    manager = PluginManager()

    assert manager.discover() == ()
    assert manager.errors == ()
