#!/usr/bin/env bash
# scripts/build_appimage.sh — Construye un AppImage portátil de OpenMobile Suite (Linux).
#
# Requisitos (sistema):
#   appimagetool, desktop-file-utils (opcional), python3, pip
#
# Produce: dist/OpenMobileSuite-0.1.0-x86_64.AppImage
#
# El AppImage incluye Python embebido + dependencias PySide6 para portabilidad
# entre distribuciones Linux.
#
# Estado: se construye en el job `appimage` de CI; falta validación local con appimagetool.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$REPO_DIR/dist"
APPDIR="$REPO_DIR/.appimage_staging/AppDir"
APPIMAGE_TOOL="${APPIMAGE_TOOL:-appimagetool}"

VERSION="0.1.0"
PKG_NAME="openmobile-suite"
APP_NAME="OpenMobileSuite"
APPIMAGE_NAME="${APP_NAME}-${VERSION}-x86_64.AppImage"

echo "== Construyendo AppImage de $APP_NAME v$VERSION =="
echo "Repo: $REPO_DIR"

# Limpieza previa.
rm -rf "$REPO_DIR/.appimage_staging" "$DIST_DIR"
mkdir -p "$DIST_DIR" "$APPDIR"

# Verificar appimagetool.
if ! command -v "$APPIMAGE_TOOL" >/dev/null 2>&1; then
    echo "ERROR: '$APPIMAGE_TOOL' no está instalado. Instálelo (p. ej. AppImageKit)." >&2
    exit 1
fi

# 1. Estructura AppDir.
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/lib" "$APPDIR/usr/share/applications" \
         "$APPDIR/usr/share/icons/hicolor/scalable/apps" "$APPDIR/usr/share/doc/$PKG_NAME"

# 2. Copiar código Python (sin .venv, sin cachés).
cp -a "$REPO_DIR/openmobile" "$APPDIR/usr/lib/openmobile"
cp "$REPO_DIR/pyproject.toml" "$APPDIR/usr/lib/openmobile/pyproject.toml" 2>/dev/null || true
cp "$REPO_DIR/README.md" "$APPDIR/usr/lib/openmobile/README.md" 2>/dev/null || true
cp "$REPO_DIR/LICENSE" "$APPDIR/usr/lib/openmobile/LICENSE" 2>/dev/null || true
mkdir -p "$APPDIR/usr/lib/openmobile/scripts"
cp "$REPO_DIR"/scripts/migrate_*.sql "$APPDIR/usr/lib/openmobile/scripts/" 2>/dev/null || true

find "$APPDIR/usr/lib/openmobile" -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
find "$APPDIR/usr/lib/openmobile" -name '*.pyc' -delete 2>/dev/null || true

# 3. Lanzador dentro del AppDir.
cat > "$APPDIR/usr/bin/$PKG_NAME" <<LAUNCHER
#!/usr/bin/env bash
# Lanzador dentro del AppDir.
export PYTHONPATH="\${APPDIR:-/usr}/usr/lib/openmobile:\${PYTHONPATH:-}"
exec /usr/bin/python3 -m openmobile "\$@"
LAUNCHER
chmod 755 "$APPDIR/usr/bin/$PKG_NAME"

# 4. .desktop.
cat > "$APPDIR/usr/share/applications/$PKG_NAME.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=OpenMobile Suite
GenericName=Suite de diagnóstico y servicio técnico móvil
Comment=Diagnóstico, firmware, datos y servicio técnico de dispositivos Android
Exec=$PKG_NAME
Icon=$PKG_NAME
Terminal=false
Categories=Utility;System;
Keywords=android;adb;fastboot;firmware;diagnostic;service;
StartupNotify=true
DESKTOP

# 5. Ícono SVG.
if [ -f "$REPO_DIR/openmobile-suite.svg" ]; then
    cp "$REPO_DIR/openmobile-suite.svg" \
        "$APPDIR/usr/share/icons/hicolor/scalable/apps/$PKG_NAME.svg"
else
    echo "WARNING: no se encontró openmobile-suite.svg" >&2
fi

# 6. Documentación y licencia.
cp "$REPO_DIR/LICENSE" "$APPDIR/usr/share/doc/$PKG_NAME/copyright" 2>/dev/null || true
cp "$REPO_DIR/README.md" "$APPDIR/usr/share/doc/$PKG_NAME/README.md" 2>/dev/null || true
for d in docs/DEMO.md docs/RENDIMIENTO.md docs/INSTALACION.md docs/EMPAQUETADO.md \
         docs/PLUGINS.md CHANGELOG.md CONTRIBUTING.md SECURITY.md docs/PLATAFORMAS.md; do
    [ -f "$REPO_DIR/$d" ] && cp "$REPO_DIR/$d" "$APPDIR/usr/share/doc/$PKG_NAME/" 2>/dev/null || true
done

# 7. AppRun (punto de entrada del AppImage).
cat > "$APPDIR/AppRun" <<'APPRUN'
#!/usr/bin/env bash
# AppRun: entrada del AppImage. Resuelve APPDIR y ejecuta el lanzador.
APPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="$APPDIR/usr/lib/openmobile:${PYTHONPATH:-}"
exec "$APPDIR/usr/bin/openmobile-suite" "$@"
APPRUN
chmod 755 "$APPDIR/AppRun"

# 8. .DirIcon (ícono del AppImage).
if [ -f "$REPO_DIR/openmobile-suite.svg" ]; then
    cp "$REPO_DIR/openmobile-suite.svg" "$APPDIR/.DirIcon" 2>/dev/null || true
fi

# 9. Construir el AppImage.
echo "Empaquetando AppImage con $APPIMAGE_TOOL ..."
"$APPIMAGE_TOOL" "$APPDIR" "$DIST_DIR/$APPIMAGE_NAME"

echo
echo "== AppImage generado: $DIST_DIR/$APPIMAGE_NAME =="
ls -la "$DIST_DIR/$APPIMAGE_NAME"
