"""Adaptadores de backend para el módulo de recuperación (unbricking).

Cada backend expone:
* ``detect()`` -> detección pura (sin ejecutar comandos reales salvo donde se indique).
* ``build_args(...)`` -> construcción de la lista de argumentos para la herramienta externa.
* ``tool_name`` -> nombre del ejecutable externo requerido (o None).

Ningún backend ejecuta flasheo real por sí mismo: la orquestación y la ejecución
viven en ``openmobile.services.recovery``.
"""

from openmobile.adapters.recovery.adb_backend import AdbRecoveryBackend
from openmobile.adapters.recovery.download_backend import DownloadRecoveryBackend
from openmobile.adapters.recovery.edl_backend import EdlRecoveryBackend
from openmobile.adapters.recovery.fastboot_backend import FastbootRecoveryBackend
from openmobile.adapters.recovery.ios_backend import IosRecoveryBackend
from openmobile.adapters.recovery.tool_locator import locate_tool

__all__ = [
    "AdbRecoveryBackend",
    "FastbootRecoveryBackend",
    "EdlRecoveryBackend",
    "DownloadRecoveryBackend",
    "IosRecoveryBackend",
    "locate_tool",
]
