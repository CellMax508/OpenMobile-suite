"""Módulo de Informes Técnicos - OpenMobile Suite.

Proporciona generación y exportación de reportes técnicos con información
de dispositivos USB/ADB/Fastboot, salud del sistema y estado de auditoría.

Soporta exportación a HTML, JSON y formatos de texto sin depender de
QtWebEngine. Todos los identificadores y comentarios están en inglés;
los mensajes de usuario están en español (es-AR)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from openmobile.adapters.device_repository import DeviceRepository
from openmobile.adapters.sqlite_adapter import SQLiteAdapter
from openmobile.core.device import DetectedDevice, DeviceSnapshot


def _format_timestamp(ts: str | None) -> str:
    """Formatea una marca de tiempo ISO en una cadena legible."""
    if not ts:
        return "N/A"
    try:
        dt = datetime.fromisoformat(ts)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return ts


def _format_device_label(device: DetectedDevice) -> str:
    """Devuelve la etiqueta legible de un dispositivo (sin exponer serial)."""
    return device.label


def generate_device_report(
    snapshot: DeviceSnapshot,
    db: SQLiteAdapter,
    include_history: bool = True,
    include_audit: bool = True,
) -> str:
    """Genera un reporte técnico HTML de los dispositivos detectados.

    Args:
        snapshot: Estado actual de la detección de dispositivos.
        db: Adaptador SQLite para acceder al historial y auditoría.
        include_history: Si incluir el historial de conexiones.
        include_audit: Si incluir información de auditoría.

    Returns:
        Contenido HTML formateado listo para mostrarse o exportarse a archivo.
    """
    lines: list[str] = []

    # Cabecera
    lines.append("<h1>Reporte Técnico OpenMobile Suite</h1>")
    lines.append(f"<p><strong>Fecha:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>")
    lines.append(f"<p><strong>Serial autorizado:</strong> {'Sí' if snapshot.serial_authorized else 'No'}</p>")
    lines.append("<hr/>")

    # Sección de herramientas
    lines.append("<h2>Estado de Herramientas</h2>")
    lines.append("<ul>")
    for tool in snapshot.tools:
        status = "✅" if tool.available else "❌"
        lines.append(f"<li>{status} {tool.name}: {tool.detail}</li>")
    lines.append("</ul>")

    # Sección de dispositivos
    lines.append("<h2>Dispositivos Detectados</h2>")
    if snapshot.devices:
        lines.append("<ul>")
        for device in snapshot.devices:
            label = _format_device_label(device)
            transport = device.transport
            state = device.state
            serial_info = f"Serial: {device.serial}" if device.serial else "Serial: oculto"
            lines.append(
                f"<li><strong>{label}</strong> "
                f"(transporte: {transport}, estado: {state}) - {serial_info}</li>"
            )
        lines.append("</ul>")
    else:
        lines.append("<p>No se detectaron dispositivos.</p>")

    # Sección de historial
    if include_history:
        lines.append("<h2>Historial de Conexiones Recientes</h2>")
        repo = DeviceRepository(db)
        recent = repo.recent_connections(limit=20)
        if recent:
            lines.append("<table border='1' cellpadding='4' cellspacing='0'>")
            lines.append(
                "<tr>"
                "<th>Fecha Conexión</th>"
                "<th>Fecha Desconexión</th>"
                "<th>Transporte</th>"
                "<th>Estado</th>"
                "<th>Serial</th>"
                "</tr>"
            )
            for entry in recent:
                lines.append(
                    f"<tr>"
                    f"<td>{_format_timestamp(entry.connected_at)}</td>"
                    f"<td>{_format_timestamp(entry.disconnected_at)}</td>"
                    f"<td>{entry.transport}</td>"
                    f"<td>{entry.state}</td>"
                    f"<td>{entry.serial or 'N/A'}</td>"
                    f"</tr>"
                )
            lines.append("</table>")
        else:
            lines.append("<p>No hay historial de conexiones.</p>")

    # Sección de auditoría
    if include_audit:
        lines.append("<h2>Últimas Acciones de Auditoría</h2>")
        # El AuditService no tiene una consulta directa, pero podemos
        # generar la sección placeholder
        lines.append("<p>La auditoría está registrada en la base de datos.</p>")

    return "\n".join(lines)


def generate_json_report(
    snapshot: DeviceSnapshot,
    db: SQLiteAdapter,
    include_history: bool = True,
) -> dict:
    """Genera un reporte técnico en formato JSON estructurado.

    Args:
        snapshot: Estado actual de la detección de dispositivos.
        db: Adaptador SQLite para acceder al historial.
        include_history: Si incluir el historial de conexiones.

    Returns:
        Diccionario JSON con todos los datos del reporte.
    """
    devices_data = []
    for device in snapshot.devices:
        devices_data.append(
            {
                "transport": device.transport,
                "state": device.state,
                "serial": device.serial,
                "vendor_id": device.vendor_id,
                "product_id": device.product_id,
                "manufacturer": device.manufacturer,
                "model": device.model,
                "product": device.product,
                "device": device.device,
                "android_version": device.android_version,
                "sdk": device.sdk,
            }
        )

    recent_connections = []
    if include_history:
        repo = DeviceRepository(db)
        for entry in repo.recent_connections(limit=50):
            recent_connections.append(
                {
                    "id": entry.id,
                    "connected_at": entry.connected_at,
                    "disconnected_at": entry.disconnected_at,
                    "transport": entry.transport,
                    "state": entry.state,
                    "serial": entry.serial,
                    "vendor_id": entry.vendor_id,
                    "product_id": entry.product_id,
                    "manufacturer": entry.manufacturer,
                    "model": entry.model,
                    "product": entry.product,
                    "device": entry.device,
                    "android_version": entry.android_version,
                    "sdk": entry.sdk,
                }
            )

    return {
        "generated_at": datetime.now().isoformat(),
        "serial_authorized": snapshot.serial_authorized,
        "devices": devices_data,
        "tools": [
            {
                "name": tool.name,
                "available": tool.available,
                "detail": tool.detail,
            }
            for tool in snapshot.tools
        ],
        "recent_connections": recent_connections,
    }


def export_report_to_file(
    content: str,
    format_type: str,
    output_path: Path,
) -> Path:
    """Exporta un reporte de texto a un archivo en el formato especificado.

    Args:
        content: Contenido de texto (HTML o JSON formateado).
        format_type: Tipo de formato - "html" o "json".
        output_path: Ruta del archivo de destino.

    Returns:
        Ruta del archivo creado.

    Raises:
        ValueError: Si el formato no es compatible.
    """
    if format_type == "html":
        output_path.write_text(content, encoding="utf-8")
    elif format_type == "json":
        # Si el contenido ya es JSON, formatearlo con indentación
        try:
            data = json.loads(content)
            output_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except (json.JSONDecodeError, TypeError):
            output_path.write_text(content, encoding="utf-8")
    else:
        raise ValueError(f"Formato no compatible: {format_type}")

    return output_path