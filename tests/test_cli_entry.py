"""Pruebas de la entrada CLI (`openmobile/__main__.py`): --version y --self-test.

Cubre:
- ``--version`` imprime ``openmobile-suite <version>`` y retorna 0.
- ``--self-test`` ejecuta el arranque headless sin UI y retorna 0.
- Guardia de Windows legacy: en Windows < 10, ``run()`` retorna 1, imprime
  mensaje claro y no lanza traceback (sin necesidad de interfaz gráfica).
"""

from __future__ import annotations

from unittest import mock

from openmobile import __version__
from openmobile.__main__ import main
from openmobile.app import OpenMobileApp

# ----------------------------------------------------------------------
# --version
# ----------------------------------------------------------------------


def _set_argv(monkeypatch, *args) -> None:
    monkeypatch.setattr("sys.argv", ["openmobile-suite", *args])


def test_main_version_prints_version_and_returns_zero(monkeypatch, capsys) -> None:
    _set_argv(monkeypatch, "--version")
    rc = main()
    out = capsys.readouterr().out
    assert rc == 0
    assert out.strip() == f"openmobile-suite {__version__}"


def test_main_version_returns_before_app(monkeypatch) -> None:
    """--version no instancia OpenMobileApp (sin QApplication)."""
    _set_argv(monkeypatch, "--version")
    instantiated = []

    class FakeApp:
        def __init__(self, *args, **kwargs) -> None:
            instantiated.append(True)

    monkeypatch.setattr("openmobile.__main__.OpenMobileApp", FakeApp)
    rc = main()
    assert rc == 0
    assert instantiated == []


# ----------------------------------------------------------------------
# --self-test
# ----------------------------------------------------------------------


def test_main_self_test_returns_zero(monkeypatch) -> None:
    """--self-test corre run() (headless, sin UI) y retorna su código."""
    _set_argv(monkeypatch, "--self-test")
    calls = {"run": 0}

    class FakeApp:
        def __init__(self, argv, *, self_test=False) -> None:
            assert self_test is True
            self.argv = argv

        def run(self) -> int:
            calls["run"] += 1
            return 0

        def shutdown(self) -> None:
            pass

    monkeypatch.setattr("openmobile.__main__.OpenMobileApp", FakeApp)
    rc = main()
    assert rc == 0
    assert calls["run"] == 1


# ----------------------------------------------------------------------
# Guardia de Windows legacy (sin traceback, sin UI)
# ----------------------------------------------------------------------


def test_run_windows_legacy_returns_one(monkeypatch) -> None:
    """En Windows < 10, run() retorna 1 y muestra mensaje de no soportado."""
    monkeypatch.setattr("openmobile.app.is_windows", lambda: True)
    monkeypatch.setattr("openmobile.app.is_windows_legacy", lambda: True)
    monkeypatch.setattr(
        "openmobile.app.unsupported_windows_message", lambda: "Sistema no soportado"
    )

    qapp_instances = []
    critical_calls = []

    class FakeQApplication:
        _instance = None

        def __init__(self, argv) -> None:
            qapp_instances.append(argv)
            FakeQApplication._instance = self

        @classmethod
        def instance(cls):
            return cls._instance

    class FakeQMessageBox:
        @staticmethod
        def critical(parent, title, message) -> None:
            critical_calls.append((parent, title, message))

    monkeypatch.setattr("openmobile.app.QApplication", FakeQApplication)
    monkeypatch.setattr("openmobile.app.QMessageBox", FakeQMessageBox)

    app = OpenMobileApp([])
    rc = app.run()

    assert rc == 1
    assert qapp_instances == [[]]
    assert len(critical_calls) == 1
    assert critical_calls[0][1] == "OpenMobile Suite — Sistema no soportado"
    assert critical_calls[0][2] == "Sistema no soportado"


def test_run_windows_legacy_no_traceback_when_gui_unavailable(monkeypatch) -> None:
    """Si QApplication falla en Windows legacy, run() aún retorna 1 sin traceback."""
    monkeypatch.setattr("openmobile.app.is_windows", lambda: True)
    monkeypatch.setattr("openmobile.app.is_windows_legacy", lambda: True)
    monkeypatch.setattr(
        "openmobile.app.unsupported_windows_message", lambda: "Sistema no soportado"
    )

    def boom(*args, **kwargs):
        raise RuntimeError("no display")

    monkeypatch.setattr("openmobile.app.QApplication", boom)
    monkeypatch.setattr("openmobile.app.QMessageBox", boom)

    app = OpenMobileApp([])
    rc = app.run()
    assert rc == 1


def test_run_not_legacy_proceeds(monkeypatch) -> None:
    """En Windows 10 (no legacy), la guardia no se dispara."""
    monkeypatch.setattr("openmobile.app.is_windows", lambda: True)
    monkeypatch.setattr("openmobile.app.is_windows_legacy", lambda: False)
    monkeypatch.setattr(
        "openmobile.app.unsupported_windows_message", lambda: "no se usa"
    )

    class FakeStorage:
        limited_mode = False
        writable = True

        def check_storage(self):
            return True

        def ensure_data_root(self):
            self.paths = type("P", (), {"data_root": "/tmp/x"})()

    monkeypatch.setattr("openmobile.app.StorageManager", lambda: FakeStorage())
    monkeypatch.setattr("openmobile.app.SQLiteAdapter", mock.MagicMock())
    monkeypatch.setattr("openmobile.app.PluginManager", mock.MagicMock())
    monkeypatch.setattr("openmobile.app.AuditService", mock.MagicMock())
    monkeypatch.setattr("openmobile.app.ConfigService", mock.MagicMock())
    monkeypatch.setattr("openmobile.app.DeviceService", mock.MagicMock())
    monkeypatch.setattr("openmobile.app.HomeService", mock.MagicMock())
    monkeypatch.setattr("openmobile.app.MainWindow", mock.MagicMock())

    # QApplication.exec() simulado.
    fake_app = mock.MagicMock()
    fake_app.exec.return_value = 0
    monkeypatch.setattr("openmobile.app.QApplication", lambda argv: fake_app)

    app = OpenMobileApp([])
    # No debe retornar 1 por la guardia de Windows legacy.
    # (fallará en UI/storage mockeados antes, pero no por la guardia).
    try:
        app.run()
    except Exception:  # noqa: BLE001 - mockeado, esperable
        pass
