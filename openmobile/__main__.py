"""Punto de entrada: `python -m openmobile`."""

from __future__ import annotations

import sys

from openmobile.app import OpenMobileApp


def main() -> int:
    app = OpenMobileApp(sys.argv)
    try:
        return app.run()
    finally:
        app.shutdown()


if __name__ == "__main__":
    sys.exit(main())
