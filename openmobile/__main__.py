"""Punto de entrada: `python -m openmobile`.

Soporta ``--version`` (imprime la versión y sale) y ``--self-test``
(cabecera, almacenamiento temporal, sin ventana, sin datos reales) para
empaquetado y pruebas de instalación.
"""

from __future__ import annotations

import argparse
import sys

from openmobile import __version__
from openmobile.app import OpenMobileApp


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="openmobile-suite")
    parser.add_argument(
        "--version",
        action="store_true",
        help="Muestra la versión de la aplicación y sale.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Ejecuta una comprobación headless (sin ventana) y sale.",
    )
    return parser


def main() -> int:
    parser = _build_parser()
    args, remaining = parser.parse_known_args()

    if args.version:
        print(f"openmobile-suite {__version__}")
        return 0

    app = OpenMobileApp(remaining, self_test=args.self_test)
    try:
        return app.run()
    finally:
        app.shutdown()


if __name__ == "__main__":
    sys.exit(main())
