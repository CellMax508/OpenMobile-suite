#!/usr/bin/env bash
# scripts/build_appimage.sh — Construye un AppImage portátil de OpenMobile Suite (Linux).
#
# Requisitos (sistema):
#   pyinstaller, appimagetool, desktop-file-utils (opcional)
#
# Produce: dist/OpenMobileSuite-0.2.0-x86_64.AppImage
#
# El AppImage empaqueta el bundle de PyInstaller (Python 3.13 + PySide6 6.12 +
# QtPdf) para que sea portable entre distribuciones Linux sin dependencias
# externas de Python.
#
# Estado: se construye en el job `appimage` de CI.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$REPO_DIR/dist"
STAGING_DIR="$REPO_DIR/.appimage_staging"
APPDIR="$STAGING_DIR/AppDir"
APPIMAGE_TOOL="${APPIMAGE_TOOL:-appimagetool}"
PYINSTALLER="${PYINSTALLER:-pyinstaller}"

VERSION="0.2.0"
PKG_NAME="openmobile-suite"
APP_NAME="OpenMobileSuite"
APPIMAGE_NAME="${APP_NAME}-${VERSION}-x86_64.AppImage"

echo "== Construyendo AppImage de $APP_NAME v$VERSION =="
echo "Repo: $REPO_DIR"

# Limpieza previa (solo lo propio, sin tocar otros artefactos en dist/).
rm -rf "$STAGING_DIR"
mkdir -p "$DIST_DIR" "$APPDIR"

# Verificar herramientas.
if ! command -v "$PYINSTALLER" >/dev/null 2>&1; then
    echo "ERROR: '$PYINSTALLER' no está instalado (pip install pyinstaller)." >&2
    exit 1
fi
if ! command -v "$APPIMAGE_TOOL" >/dev/null 2>&1 && [ ! -x "$APPIMAGE_TOOL" ]; then
    echo "ERROR: '$APPIMAGE_TOOL' no está instalado. Instálelo (p. ej. AppImageKit)." >&2
    exit 1
fi

# 1. Construir el bundle con PyInstaller (Python + PySide6 + QtPdf).
echo "== Construyendo bundle con PyInstaller =="
rm -rf "$REPO_DIR/build" "$DIST_DIR/$PKG_NAME"
"$PYINSTALLER" --noconfirm --clean --distpath "$DIST_DIR" --workpath "$REPO_DIR/build" \
    "$REPO_DIR/packaging/linux/openmobile-suite.spec"

BUNDLE="$DIST_DIR/$PKG_NAME"
if [ ! -x "$BUNDLE/$PKG_NAME" ]; then
    echo "ERROR: no se generó el bundle de PyInstaller en $BUNDLE" >&2
    exit 1
fi

# 2. Estructura AppDir.
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/lib" "$APPDIR/usr/share/applications" \
         "$APPDIR/usr/share/icons/hicolor/scalable/apps" \
         "$APPDIR/usr/share/doc/$PKG_NAME"

# 3. Copiar el bundle completo.
cp -a "$BUNDLE" "$APPDIR/usr/lib/$PKG_NAME"
ln -sf "../lib/$PKG_NAME/$PKG_NAME" "$APPDIR/usr/bin/$PKG_NAME"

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
cp "$APPDIR/usr/share/applications/$PKG_NAME.desktop" "$APPDIR/$PKG_NAME.desktop"

# 5. Ícono SVG.
if [ -f "$REPO_DIR/openmobile-suite.svg" ]; then
    cp "$REPO_DIR/openmobile-suite.svg" \
        "$APPDIR/usr/share/icons/hicolor/scalable/apps/$PKG_NAME.svg"
    cp "$REPO_DIR/openmobile-suite.svg" "$APPDIR/$PKG_NAME.svg"
    cp "$REPO_DIR/openmobile-suite.svg" "$APPDIR/.DirIcon" 2>/dev/null || true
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
# AppRun: entrada del AppImage. Ejecuta el bundle de PyInstaller incluido.
APPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "$APPDIR/usr/lib/openmobile-suite/openmobile-suite" "$@"
APPRUN
chmod 755 "$APPDIR/AppRun"

# 8. Construir el AppImage. APPIMAGE_EXTRACT_AND_RUN evita requerir FUSE al
#    ejecutar appimagetool (útil en CI y contenedores).
echo "Empaquetando AppImage con $APPIMAGE_TOOL ..."
APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 "$APPIMAGE_TOOL" --no-appstream \
    "$APPDIR" "$DIST_DIR/$APPIMAGE_NAME"

# Limpiar el bundle intermedio para dejar solo el AppImage en dist/.
rm -rf "$BUNDLE" "$REPO_DIR/build" "$STAGING_DIR"

echo
echo "== AppImage generado: $DIST_DIR/$APPIMAGE_NAME =="
ls -la "$DIST_DIR/$APPIMAGE_NAME"
