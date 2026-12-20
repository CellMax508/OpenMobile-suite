"""Pruebas de plugins de fabricante aportados por el usuario (ETAPA 8).

Cubren:
- Descubrimiento de plugins de usuario desde directorio (archivo .py y paquete).
- Aislamiento de fallos: sintaxis rota, sin PLUGIN, PLUGIN inválido, metadatos inválidos.
- Duplicados frente a plugins internos y frente a otros plugins de usuario.
- install() / remove() / reload() con auditoría.
- Plantilla de ejemplo válida y cargable.
- Modo limitado: carga y gestiona plugins de usuario.
- UI: SettingsView muestra ruta/listado/errores; install/remove/reload actualizan la lista;
  Inicio y VendorLabView reflejan el cambio; VendorLabView usa PluginManager compartido.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.sections import SECTIONS, Section
from openmobile.core.storage import StorageManager
from openmobile.plugins.manager import PluginManager
from openmobile.services.audit_service import AuditService
from openmobile.services.device_service import DeviceService
from openmobile.services.home_service import HomeService
from openmobile.ui.main_window import MainWindow
from openmobile.ui.vendor_lab_view import VendorLabView
from openmobile.ui.views import SettingsView

# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Plugins de usuario de prueba
# ---------------------------------------------------------------------------

VALID_USER_PLUGIN = '''\
from openmobile.core.plugin import FirmwareSource, PluginMetadata, VendorPlugin


class TestUserPlugin(VendorPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="test-user-vendor",
            display_name="Test User Vendor",
            vendors=("TestCorp",),
            capabilities=("detect",),
            description="Plugin de usuario de prueba.",
        )

    def detect(self, properties: dict[str, str]) -> bool:
        return str(properties.get("ro.product.manufacturer", "")).strip().lower() == "testcorp"

    @property
    def firmware_sources(self) -> tuple[FirmwareSource, ...]:
        return ()

    @property
    def partition_info(self) -> dict[str, str]:
        return {}

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return ()

PLUGIN = TestUserPlugin()
'''

VALID_USER_PLUGIN_PACKAGE_INIT = '''\
from openmobile.core.plugin import PluginMetadata, VendorPlugin


class PackageUserPlugin(VendorPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="package-user-vendor",
            display_name="Package User Vendor",
            vendors=("PackageCorp",),
            capabilities=("detect",),
            description="Plugin de paquete de usuario de prueba.",
        )

    def detect(self, properties: dict[str, str]) -> bool:
        return False

    @property
    def firmware_sources(self) -> tuple:
        return ()

    @property
    def partition_info(self) -> dict[str, str]:
        return {}

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return ()

PLUGIN = PackageUserPlugin()
'''

PLUGIN_NO_PLUGIN_ATTR = "X = 1\n"

PLUGIN_INVALID_PLUGIN = "PLUGIN = object()\n"

PLUGIN_BAD_ID = '''\
from openmobile.core.plugin import PluginMetadata, VendorPlugin


class BadIdPlugin(VendorPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="Bad Id!",
            display_name="Bad Id",
            vendors=("BadCorp",),
            capabilities=("detect",),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        return False

    @property
    def firmware_sources(self) -> tuple:
        return ()

    @property
    def partition_info(self) -> dict[str, str]:
        return {}

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return ()

PLUGIN = BadIdPlugin()
'''

PLUGIN_EMPTY_NAME = '''\
from openmobile.core.plugin import PluginMetadata, VendorPlugin


class EmptyNamePlugin(VendorPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="empty-name",
            display_name="",
            vendors=("EmptyCorp",),
            capabilities=("detect",),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        return False

    @property
    def firmware_sources(self) -> tuple:
        return ()

    @property
    def partition_info(self) -> dict[str, str]:
        return {}

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return ()

PLUGIN = EmptyNamePlugin()
'''

PLUGIN_EMPTY_VENDORS = '''\
from openmobile.core.plugin import PluginMetadata, VendorPlugin


class EmptyVendorsPlugin(VendorPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="empty-vendors",
            display_name="Empty Vendors",
            vendors=(),
            capabilities=("detect",),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        return False

    @property
    def firmware_sources(self) -> tuple:
        return ()

    @property
    def partition_info(self) -> dict[str, str]:
        return {}

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return ()

PLUGIN = EmptyVendorsPlugin()
'''

DUPLICATE_INTERNAL_PLUGIN_ID = '''\
from openmobile.core.plugin import PluginMetadata, VendorPlugin


class DuplicateInternalPlugin(VendorPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="motorola",
            display_name="Duplicate Motorola",
            vendors=("DupCorp",),
            capabilities=("detect",),
        )

    def detect(self, properties: dict[str, str]) -> bool:
        return False

    @property
    def firmware_sources(self) -> tuple:
        return ()

    @property
    def partition_info(self) -> dict[str, str]:
        return {}

    @property
    def manufacturer_notices(self) -> tuple[str, ...]:
        return ()

PLUGIN = DuplicateInternalPlugin()
'''

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _write_user_plugin(tmp_path: Path, filename: str, content: str) -> Path:
    path = tmp_path / filename
    path.write_text(content, encoding="utf-8")
    return path


def _write_user_plugin_package(tmp_path: Path, name: str, files: dict[str, str]) -> Path:
    package = tmp_path / name
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    for filename, content in files.items():
        (package / filename).write_text(content, encoding="utf-8")
    return package


def _vendor_lab_section() -> Section:
    for section in SECTIONS:
        if section.key == "vendor_lab":
            return section
    raise AssertionError("Sección vendor_lab no encontrada")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def user_plugins_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Directorio temporal de plugins de usuario, usado como OPENMOBILE_PLUGINS_DIR."""
    d = tmp_path / "user_plugins"
    d.mkdir()
    monkeypatch.setenv("OPENMOBILE_PLUGINS_DIR", str(d))
    return d


@pytest.fixture
def user_manager(user_plugins_dir: Path) -> PluginManager:
    """PluginManager con directorio de usuario temporal."""
    return PluginManager(user_dir=user_plugins_dir)


# ---------------------------------------------------------------------------
# Descubrimiento de plugins de usuario
# ---------------------------------------------------------------------------


def test_discover_user_plugin_from_file(user_manager: PluginManager, user_plugins_dir: Path) -> None:
    _write_user_plugin(user_plugins_dir, "test_vendor.py", VALID_USER_PLUGIN)
    metadata = user_manager.discover()

    ids = [m.plugin_id for m in metadata]
    assert "test-user-vendor" in ids
    user_plugin = next(p for p in user_manager.user_plugins())
    assert user_plugin.metadata.display_name == "Test User Vendor"
    assert user_manager.errors == ()


def test_discover_user_plugin_from_package(
    user_manager: PluginManager, user_plugins_dir: Path
) -> None:
    _write_user_plugin_package(
        user_plugins_dir,
        "pkg_vendor",
        {"__init__.py": VALID_USER_PLUGIN_PACKAGE_INIT},
    )
    metadata = user_manager.discover()

    ids = [m.plugin_id for m in metadata]
    assert "package-user-vendor" in ids
    user_plugin = next(p for p in user_manager.user_plugins())
    assert user_plugin.metadata.plugin_id == "package-user-vendor"


def test_user_plugin_detect_via_getprop(user_manager: PluginManager, user_plugins_dir: Path) -> None:
    _write_user_plugin(user_plugins_dir, "test_vendor.py", VALID_USER_PLUGIN)
    user_manager.discover()

    plugin = next(p for p in user_manager.user_plugins())
    assert plugin.detect({"ro.product.manufacturer": "TestCorp"}) is True
    assert plugin.detect({"ro.product.manufacturer": "Google"}) is False


# ---------------------------------------------------------------------------
# Aislamiento de fallos
# ---------------------------------------------------------------------------


def test_broken_plugin_syntax_error_no_boot_break(
    user_manager: PluginManager, user_plugins_dir: Path
) -> None:
    _write_user_plugin(user_plugins_dir, "broken.py", "def foo(\n")  # sintaxis rota
    user_manager.discover()

    assert user_manager.user_plugins() == ()
    assert any("Error al importar" in e for e in user_manager.errors)


def test_plugin_without_plug_in_attr(user_manager: PluginManager, user_plugins_dir: Path) -> None:
    _write_user_plugin(user_plugins_dir, "no_plugin.py", PLUGIN_NO_PLUGIN_ATTR)
    user_manager.discover()

    assert user_manager.user_plugins() == ()
    assert any("no exporta PLUGIN" in e for e in user_manager.errors)


def test_plugin_invalid_plug_in(user_manager: PluginManager, user_plugins_dir: Path) -> None:
    _write_user_plugin(user_plugins_dir, "invalid_plugin.py", PLUGIN_INVALID_PLUGIN)
    user_manager.discover()

    assert user_manager.user_plugins() == ()
    assert any("no es una instancia de VendorPlugin" in e for e in user_manager.errors)


def test_plugin_invalid_metadata_bad_id(
    user_manager: PluginManager, user_plugins_dir: Path
) -> None:
    _write_user_plugin(user_plugins_dir, "bad_id.py", PLUGIN_BAD_ID)
    user_manager.discover()

    assert user_manager.user_plugins() == ()
    assert any("plugin_id inválido" in e for e in user_manager.errors)


def test_plugin_invalid_metadata_empty_name(
    user_manager: PluginManager, user_plugins_dir: Path
) -> None:
    _write_user_plugin(user_plugins_dir, "empty_name.py", PLUGIN_EMPTY_NAME)
    user_manager.discover()

    assert user_manager.user_plugins() == ()
    assert any("display_name vacío" in e for e in user_manager.errors)


def test_plugin_invalid_metadata_empty_vendors(
    user_manager: PluginManager, user_plugins_dir: Path
) -> None:
    _write_user_plugin(user_plugins_dir, "empty_vendors.py", PLUGIN_EMPTY_VENDORS)
    user_manager.discover()

    assert user_manager.user_plugins() == ()
    assert any("vendors vacío" in e for e in user_manager.errors)


# ---------------------------------------------------------------------------
# Duplicados
# ---------------------------------------------------------------------------


def test_duplicate_vs_internal_plugin_ignored(
    user_manager: PluginManager, user_plugins_dir: Path
) -> None:
    """Un plugin de usuario con plugin_id de un plugin built-in se ignora (internal wins)."""
    _write_user_plugin(user_plugins_dir, "dup_motorola.py", DUPLICATE_INTERNAL_PLUGIN_ID)
    metadata = user_manager.discover()

    # El built-in motorola debe seguir presente; el de usuario no se registra.
    ids = [m.plugin_id for m in metadata]
    assert "motorola" in ids
    assert not any(
        m.plugin_id == "motorola" and m.display_name == "Duplicate Motorola" for m in metadata
    )
    assert any("duplicado" in e.lower() for e in user_manager.errors)


def test_duplicate_between_two_user_plugins(
    user_manager: PluginManager, user_plugins_dir: Path
) -> None:
    """Dos plugins de usuario con el mismo plugin_id: el primero gana, el segundo se ignora."""
    _write_user_plugin(user_plugins_dir, "first.py", VALID_USER_PLUGIN)
    _write_user_plugin(user_plugins_dir, "second.py", VALID_USER_PLUGIN)
    user_manager.discover()

    ids = [m.plugin_id for m in user_manager.metadata]
    assert ids.count("test-user-vendor") == 1
    assert len(user_manager.user_plugins()) == 1
    assert any("duplicado" in e.lower() for e in user_manager.errors)


# ---------------------------------------------------------------------------
# install / remove / reload + auditoría
# ---------------------------------------------------------------------------


def test_install_copies_and_reloads(user_manager: PluginManager, user_plugins_dir: Path) -> None:
    source = _write_user_plugin(user_plugins_dir.parent, "to_install.py", VALID_USER_PLUGIN)
    user_manager.discover()  # primero sin el plugin

    assert "test-user-vendor" not in [m.plugin_id for m in user_manager.metadata]

    user_manager.install(source)

    assert "test-user-vendor" in [m.plugin_id for m in user_manager.metadata]
    # El archivo fue copiado al directorio de usuario.
    assert (user_plugins_dir / "to_install.py").exists()
    # El plugin es detectable.
    plugin = next(p for p in user_manager.user_plugins())
    assert plugin.detect({"ro.product.manufacturer": "TestCorp"}) is True


def test_install_rejects_invalid_without_copying(
    user_manager: PluginManager, user_plugins_dir: Path
) -> None:
    source = _write_user_plugin(user_plugins_dir.parent, "broken_install.py", PLUGIN_BAD_ID)
    before_count = len(user_manager.plugins)

    user_manager.install(source)

    # No se copió nada al directorio de usuario.
    assert not (user_plugins_dir / "broken_install.py").exists()
    assert len(user_manager.plugins) == before_count
    assert any("inválido" in e or "duplicado" in e for e in user_manager.errors)


def test_install_duplicate_not_installed(
    user_manager: PluginManager, user_plugins_dir: Path
) -> None:
    """install() de un plugin con plugin_id ya presente no lo copia."""
    _write_user_plugin(user_plugins_dir, "existing.py", VALID_USER_PLUGIN)
    user_manager.discover()

    source = _write_user_plugin(user_plugins_dir.parent, "dup.py", VALID_USER_PLUGIN)
    user_manager.install(source)

    # No se copió el duplicado.
    assert not (user_plugins_dir / "dup.py").exists()
    assert len(user_manager.user_plugins()) == 1


def test_remove_only_user_plugin(user_manager: PluginManager, user_plugins_dir: Path) -> None:
    _write_user_plugin(user_plugins_dir, "removable.py", VALID_USER_PLUGIN)
    user_manager.discover()

    assert "test-user-vendor" in [m.plugin_id for m in user_manager.metadata]

    user_manager.remove("test-user-vendor")

    assert "test-user-vendor" not in [m.plugin_id for m in user_manager.metadata]
    assert not (user_plugins_dir / "removable.py").exists()


def test_remove_internal_plugin_not_allowed(user_manager: PluginManager) -> None:
    """remove() nunca elimina plugins internos (built-in)."""
    user_manager.discover()
    before = len(user_manager.plugins)

    user_manager.remove("motorola")

    assert len(user_manager.plugins) == before
    assert "motorola" in [m.plugin_id for m in user_manager.metadata]


def test_remove_nonexistent_plugin(user_manager: PluginManager) -> None:
    user_manager.discover()
    user_manager.remove("no-existe")

    assert any("no encontrado" in e for e in user_manager.errors)


def test_reload_recovers_after_user_plugin_changes(
    user_manager: PluginManager, user_plugins_dir: Path
) -> None:
    _write_user_plugin(user_plugins_dir, "reloadable.py", VALID_USER_PLUGIN)
    user_manager.discover()
    assert "test-user-vendor" in [m.plugin_id for m in user_manager.metadata]

    # Modificar el archivo y recargar.
    _write_user_plugin(user_plugins_dir, "reloadable.py", VALID_USER_PLUGIN)
    user_manager.reload()
    assert "test-user-vendor" in [m.plugin_id for m in user_manager.metadata]


# ---------------------------------------------------------------------------
# Plantilla de ejemplo
# ---------------------------------------------------------------------------


def test_create_example_template_is_valid_and_loadable(
    user_manager: PluginManager, user_plugins_dir: Path
) -> None:
    target = user_plugins_dir / "example_vendor.py"
    user_manager.create_example_template(target)

    assert target.exists()
    user_manager.discover()

    ids = [m.plugin_id for m in user_manager.metadata]
    assert "example-vendor" in ids
    plugin = next(p for p in user_manager.user_plugins())
    assert plugin.metadata.display_name == "Example Vendor"


# ---------------------------------------------------------------------------
# Modo limitado
# ---------------------------------------------------------------------------


def test_limited_mode_loads_and_manages_user_plugins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """En modo limitado (HDD no disponible) se cargan y gestionan plugins de usuario."""
    monkeypatch.setenv("OPENMOBILE_LOCAL_SHARE", str(tmp_path / "local_share"))
    data_root = tmp_path / "no_such_mount" / "openmobile-suite"
    cache_dir = tmp_path / "cache"
    storage = StorageManager(data_root=data_root, cache_dir=cache_dir)
    storage.check_storage()
    assert storage.limited_mode is True

    user_dir = tmp_path / "user_plugins"
    user_dir.mkdir()
    _write_user_plugin(user_dir, "limited_vendor.py", VALID_USER_PLUGIN)

    manager = PluginManager(user_dir=user_dir)
    metadata = manager.discover()

    assert "test-user-vendor" in [m.plugin_id for m in metadata]
    assert len(manager.user_plugins()) == 1


# ---------------------------------------------------------------------------
# UI: SettingsView
# ---------------------------------------------------------------------------


def test_settings_view_shows_plugin_dir_and_list(
    qtbot, tmp_storage: StorageManager
) -> None:
    manager = PluginManager(user_dir=tmp_storage.paths.cache_dir / "plugins")
    manager.discover()
    settings = SettingsView(tmp_storage, plugin_manager=manager)
    qtbot.addWidget(settings)

    assert str(manager.user_dir) in settings._plugin_dir_label.text()
    assert "internos" in settings._plugin_count_label.text()


def test_settings_view_plugin_list_reflects_user_plugins(
    qtbot, tmp_storage: StorageManager, user_plugins_dir: Path
) -> None:
    _write_user_plugin(user_plugins_dir, "ui_vendor.py", VALID_USER_PLUGIN)
    manager = PluginManager(user_dir=user_plugins_dir)
    manager.discover()

    settings = SettingsView(tmp_storage, plugin_manager=manager)
    qtbot.addWidget(settings)

    texts = [
        settings._plugin_list.item(i).text()
        for i in range(settings._plugin_list.count())
    ]
    assert any("Test User Vendor" in t and "usuario" in t for t in texts)


def test_settings_install_updates_list_and_notifies(
    qtbot, tmp_storage: StorageManager, user_plugins_dir: Path
) -> None:
    manager = PluginManager(user_dir=user_plugins_dir)
    manager.discover()

    settings = SettingsView(tmp_storage, plugin_manager=manager)
    qtbot.addWidget(settings)

    source = _write_user_plugin(user_plugins_dir.parent, "install_via_ui.py", VALID_USER_PLUGIN)

    with patch(
        "PySide6.QtWidgets.QFileDialog.getOpenFileName",
        return_value=(str(source), "Plugins (*.py)"),
    ):
        settings._on_install_plugin()

    assert "test-user-vendor" in [m.plugin_id for m in manager.metadata]
    texts = [
        settings._plugin_list.item(i).text()
        for i in range(settings._plugin_list.count())
    ]
    assert any("Test User Vendor" in t for t in texts)


def test_settings_remove_only_user_plugin(
    qtbot, tmp_storage: StorageManager, user_plugins_dir: Path
) -> None:
    _write_user_plugin(user_plugins_dir, "ui_remove.py", VALID_USER_PLUGIN)
    manager = PluginManager(user_dir=user_plugins_dir)
    manager.discover()

    settings = SettingsView(tmp_storage, plugin_manager=manager)
    qtbot.addWidget(settings)

    # Seleccionar el plugin de usuario en la lista.
    for i in range(settings._plugin_list.count()):
        if "Test User Vendor" in settings._plugin_list.item(i).text():
            settings._plugin_list.setCurrentRow(i)
            break

    settings._on_remove_plugin()

    assert "test-user-vendor" not in [m.plugin_id for m in manager.metadata]


# ---------------------------------------------------------------------------
# UI: VendorLabView usa PluginManager compartido
# ---------------------------------------------------------------------------


def test_vendor_lab_view_uses_shared_plugin_manager(
    qtbot, tmp_storage: StorageManager
) -> None:
    manager = PluginManager(user_dir=tmp_storage.paths.cache_dir / "plugins")
    manager.discover()
    section = _vendor_lab_section()
    service = HomeService(
        AuditService(tmp_storage.paths.db_path), manager, tmp_storage
    )
    view = VendorLabView(section, service, tmp_storage, plugin_manager=manager)
    qtbot.addWidget(view)

    assert view._plugin_manager is manager


# ---------------------------------------------------------------------------
# Inicio y VendorLabView reflejan cambios de plugins
# ---------------------------------------------------------------------------


def test_plugins_changed_refreshes_home_and_vendor_lab(
    qtbot, tmp_storage: StorageManager, user_plugins_dir: Path, db: SQLiteAdapter, device_service: DeviceService
) -> None:
    manager = PluginManager(user_dir=user_plugins_dir)
    manager.discover()
    tmp_storage.paths.data_root.mkdir(parents=True, exist_ok=True)
    tmp_storage.check_storage()
    tmp_storage.ensure_data_root()
    service = HomeService(AuditService(db), manager, tmp_storage, device_service=device_service)
    section = _vendor_lab_section()
    vendor_lab = VendorLabView(section, service, tmp_storage, plugin_manager=manager)
    qtbot.addWidget(vendor_lab)

    window = MainWindow(
        tmp_storage, home_service=service, device_service=device_service, plugin_manager=manager
    )
    qtbot.addWidget(window)

    home = window.views[0]
    # 9 plugins built-in cargados inicialmente.
    assert "Plugins de fabricante cargados: 9" in home.plugins_label.text()

    # Instalar un plugin de usuario desde SettingsView.
    settings = window.views[-1]
    assert isinstance(settings, SettingsView)

    source = _write_user_plugin(user_plugins_dir.parent, "reflect_vendor.py", VALID_USER_PLUGIN)

    with patch(
        "PySide6.QtWidgets.QFileDialog.getOpenFileName",
        return_value=(str(source), "Plugins (*.py)"),
    ):
        settings._on_install_plugin()

    # Inicio y VendorLabView reflejan el nuevo conteo (10 plugins).
    assert "Plugins de fabricante cargados: 10" in home.plugins_label.text()
    assert vendor_lab._plugins_list.count() == 10
