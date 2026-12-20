#!/usr/bin/env bash
# scripts/build_all_linux.sh — Construye todos los paquetes Linux de OpenMobile Suite.
#
# Ejecuta: build_deb.sh, build_rpm.sh, build_appimage.sh (los que tengan herramientas disponibles).
#
# Produce artefactos en dist/:
#   openmobile-suite_0.1.0_all.deb
#   openmobile-suite-0.1.0-1.noarch.rpm (si rpmbuild está disponible)
#   OpenMobileSuite-0.1.0-x86_64.AppImage (si appimagetool está disponible)
#
# Estado: orchestración de empaquetado Linux. Todos los scripts individuales son
# ejecutables; cada uno falla de forma independiente sin detener a los demás.
set -uo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$REPO_DIR/dist"

SCRIPTS=(
    "$REPO_DIR/scripts/build_deb.sh"
    "$REPO_DIR/scripts/build_rpm.sh"
    "$REPO_DIR/scripts/build_appimage.sh"
)

echo "== Construyendo todos los paquetes Linux de OpenMobile Suite =="
echo "Repo: $REPO_DIR"
mkdir -p "$DIST_DIR"

for script in "${SCRIPTS[@]}"; do
    echo
    echo "------------------------------------------------------------"
    echo "Ejecutando: $script"
    echo "------------------------------------------------------------"
    if [ ! -x "$script" ]; then
        chmod +x "$script"
    fi
    if bash "$script"; then
        echo "[OK] $script completado."
    else
        echo "[WARN] $script falló (ver salida arriba). Continuando con el siguiente."
    fi
done

echo
echo "== Todos los paquetes Linux procesados. Artefactos en $DIST_DIR/ =="
ls -la "$DIST_DIR" 2>/dev/null || true
