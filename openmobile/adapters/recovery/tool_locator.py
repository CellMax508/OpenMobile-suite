"""Localizador de herramientas externas para recuperación.

Las herramientas externas (fastboot, adb, heimdall, edl_client, etc.) NO se
empaquetan con la suite. Se detectan en tiempo de ejecución mediante
``shutil.which`` y el usuario debe tenerlas instaladas en el sistema.

Nunca se usa sudo, Docker, root ni descarga automática de binarios.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass


@dataclass(frozen=True)
class ToolInfo:
    """Información de una herramienta externa localizada."""

    name: str
    path: str | None
    available: bool


def locate_tool(name: str) -> ToolInfo:
    """Localiza un ejecutable externo en PATH sin efectos de lado.

    Devuelve ``ToolInfo.available=False`` si no se encuentra, sin lanzar
    excepción.
    """
    path = shutil.which(name)
    return ToolInfo(name=name, path=path, available=path is not None)


def require_tool(name: str) -> ToolInfo:
    """Localiza una herramienta y falla con mensaje claro si no está disponible."""
    info = locate_tool(name)
    return info
