"""Pruebas del módulo de informes (ETAPA 4)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.device import DetectedDevice, DeviceSnapshot, ToolStatus
from openmobile.reports import (
    export_report_to_file,
    generate_device_report,
    generate_json_report,
)


@pytest.fixture
def mock_db() -> SQLiteAdapter:
    # No usamos spec=SQLiteAdapter porque accede a connection.execute directamente
    db = MagicMock()
    # Mocking connection and execute behavior
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.execute.return_value = mock_cursor
    mock_cursor.fetchall.return_value = []
    db.connection = mock_conn
    return db


@pytest.fixture
def sample_snapshot() -> DeviceSnapshot:
    tools = (
        ToolStatus(name="adb", available=True, detail="OK"),
        ToolStatus(name="fastboot", available=False, detail="Not found"),
    )
    devices = (
        DetectedDevice(
            transport="usb",
            state="device",
            serial="SN123456",
            vendor_id="0x1234",
            product_id="0x5678",
            model="Pixel 6",
        ),
    )
    return DeviceSnapshot(
        devices=devices,
        tools=tools,
        serial_authorized=True,
    )


def test_generate_device_report_html(sample_snapshot: DeviceSnapshot, mock_db: SQLiteAdapter) -> None:
    html = generate_device_report(sample_snapshot, mock_db)
    assert "<h1>Reporte Técnico OpenMobile Suite</h1>" in html
    assert "Pixel 6" in html
    assert "SN123456" in html
    assert "adb: OK" in html
    assert "fastboot: Not found" in html
    assert "✅" in html
    assert "❌" in html


def test_generate_json_report(sample_snapshot: DeviceSnapshot, mock_db: SQLiteAdapter) -> None:
    report = generate_json_report(sample_snapshot, mock_db)
    assert isinstance(report, dict)
    assert report["serial_authorized"] is True
    assert len(report["devices"]) == 1
    assert report["devices"][0]["serial"] == "SN123456"
    assert len(report["tools"]) == 2
    assert report["tools"][0]["name"] == "adb"
    assert report["tools"][0]["available"] is True


def test_export_report_to_file(tmp_path: Path) -> None:
    content = "<html><body>Test</body></html>"
    output = tmp_path / "report.html"
    export_report_to_file(content, "html", output)
    assert output.exists()
    assert output.read_text(encoding="utf-8") == content

    json_content = '{"test": true}'
    output_json = tmp_path / "report.json"
    export_report_to_file(json_content, "json", output_json)
    assert output_json.exists()
    # Should be pretty-printed
    data = json.loads(output_json.read_text(encoding="utf-8"))
    assert data["test"] is True


def test_export_report_to_file_invalid_format(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Formato no compatible"):
        export_report_to_file("content", "pdf", tmp_path / "report.pdf")
