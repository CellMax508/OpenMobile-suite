#!/usr/bin/env bash
# scripts/run_installed.sh — Ejecuta el código instalado en una copia extraída del .deb.
# Útil para validar el .deb sin instalarlo en el sistema (sin tocar ~/.local/share/applications).
set -euo pipefail

DEB_ROOT="${1:-${TMPDIR:-/tmp}/openmobile-suite-debroot}"
PY="${2:-/usr/bin/python3}"

export PYTHONPATH="$DEB_ROOT/opt/openmobile-suite:${PYTHONPATH:-}"
export QT_QPA_PLATFORM=offscreen

exec "$PY" -m openmobile "$@"
