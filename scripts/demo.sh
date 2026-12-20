#!/usr/bin/env bash
# Demo reproducible de OpenMobile Suite (ETAPA 10).
#
# Usa almacenamiento temporal (OPENMOBILE_LOCAL_SHARE y OPENMOBILE_DATA_ROOT)
# y no toca la DB real de ~/.local/share/openmobile-suite.
# No simula hardware: usa archivos de prueba generados (PDF, imagen, Gerber) y
# servicios reales de la aplicación.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEMO_ROOT="${OPENMOBILE_DEMO_ROOT:-${TMPDIR:-/tmp}/openmobile-suite-demo}"
DATA_ROOT="$DEMO_ROOT/data_root"
LOCAL_SHARE="$DEMO_ROOT/local_share"

export OPENMOBILE_DEMO_ROOT="$DEMO_ROOT"
export OPENMOBILE_DATA_ROOT="$DATA_ROOT"
export OPENMOBILE_LOCAL_SHARE="$LOCAL_SHARE"
export QT_QPA_PLATFORM=offscreen

if [ -x "$REPO_DIR/.venv/bin/python" ]; then
    PY="$REPO_DIR/.venv/bin/python"
else
    PY="${PYTHON:-python3}"
fi
RUN="$REPO_DIR/scripts/demo_run.py"

echo "== Directorio de trabajo del demo: $DEMO_ROOT =="
rm -rf "$DEMO_ROOT"
mkdir -p "$DATA_ROOT" "$LOCAL_SHARE"

echo
echo "== 1. Arranque normal (modo disponible) =="
"$PY" "$RUN" --mode normal

echo
echo "== 2. Arranque limitado (HDD no disponible) =="
OPENMOBILE_DATA_ROOT="$DEMO_ROOT/no_such_mount/openmobile-suite" "$PY" "$RUN" --mode limited

echo
echo "== Demo completa sin errores =="
