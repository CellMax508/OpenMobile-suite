#!/usr/bin/env bash
# scripts/build_deb.sh — Construye el .deb nativo de OpenMobile Suite sin sudo.
#
# Requisitos (sistema, ya instalados en este entorno):
#   dpkg-deb, fakeroot
#
# Produce: dist/openmobile-suite_<version>_all.deb
#
# El .deb NO empaqueta el .venv (519 MB). El launcher ejecuta python3 del
# sistema sobre el código instalado en /opt/openmobile-suite.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEBIAN_DIR="$REPO_DIR/debian"
DIST_DIR="$REPO_DIR/dist"
STAGING="$REPO_DIR/.build_deb_staging"

VERSION="0.1.0"
PKG_NAME="openmobile-suite"
DEB_NAME="${PKG_NAME}_${VERSION}_all.deb"

echo "== Construyendo .deb nativo de $PKG_NAME v$VERSION =="
echo "Repo: $REPO_DIR"

# Limpieza previa de staging y dist.
rm -rf "$STAGING" "$DIST_DIR/$DEB_NAME"
mkdir -p "$DIST_DIR"

# Estructura del paquete (destdir dentro de staging).
PKGROOT="$STAGING/pkg"
mkdir -p "$PKGROOT"

# 1. Código Python en /opt/openmobile-suite (sin .venv, sin __pycache__).
CODE_DIR="$PKGROOT/opt/$PKG_NAME"
mkdir -p "$CODE_DIR"
cp -a "$REPO_DIR/openmobile" "$CODE_DIR/openmobile"
cp "$REPO_DIR/__main__.py" "$CODE_DIR/__main__.py" 2>/dev/null || true
cp "$REPO_DIR/pyproject.toml" "$CODE_DIR/pyproject.toml" 2>/dev/null || true
cp "$REPO_DIR/README.md" "$CODE_DIR/README.md" 2>/dev/null || true
cp "$REPO_DIR/LICENSE" "$CODE_DIR/LICENSE" 2>/dev/null || true

# Migraciones SQL: sqlite_adapter las busca en <code_dir>/scripts (parents[2]).
mkdir -p "$CODE_DIR/scripts"
cp "$REPO_DIR"/scripts/migrate_*.sql "$CODE_DIR/scripts/"

# Eliminar cachés de Python (no empaquetar).
find "$CODE_DIR" -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
find "$CODE_DIR" -name '*.pyc' -delete 2>/dev/null || true

# 2. Launcher /usr/bin/openmobile-suite -> python3 del sistema sobre el código instalado.
BIN_DIR="$PKGROOT/usr/bin"
mkdir -p "$BIN_DIR"
cat > "$BIN_DIR/$PKG_NAME" <<LAUNCHER
#!/usr/bin/env bash
# Launcher de OpenMobile Suite. Ejecuta el paquete instalado con python3 del sistema.
exec /usr/bin/python3 -m openmobile "\$@"
LAUNCHER
chmod 755 "$BIN_DIR/$PKG_NAME"

# Para que `python3 -m openmobile` funcione desde /opt, añadir un .pth o PYTHONPATH.
# El launcher establece PYTHONPATH=/opt/openmobile-suite para localizar el paquete.
cat > "$BIN_DIR/$PKG_NAME" <<LAUNCHER
#!/usr/bin/env bash
# Launcher de OpenMobile Suite. Ejecuta el paquete instalado con python3 del sistema.
export PYTHONPATH="/opt/$PKG_NAME:\${PYTHONPATH:-}"
exec /usr/bin/python3 -m openmobile "\$@"
LAUNCHER
chmod 755 "$BIN_DIR/$PKG_NAME"

# 3. .desktop en /usr/share/applications.
DESKTOP_DIR="$PKGROOT/usr/share/applications"
mkdir -p "$DESKTOP_DIR"
cat > "$DESKTOP_DIR/$PKG_NAME.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=OpenMobile Suite
GenericName=Suite de diagnóstico y servicio técnico móvil
Comment=Diagnóstico, firmware, datos y servicio técnico de dispositivos Android
Exec=/usr/bin/$PKG_NAME
Icon=$PKG_NAME
Terminal=false
Categories=Utility;System;
Keywords=android;adb;fastboot;firmware;diagnostic;service;
StartupNotify=true
DESKTOP

# 4. Ícono SVG en /usr/share/icons/hicolor/scalable/apps.
ICON_DIR="$PKGROOT/usr/share/icons/hicolor/scalable/apps"
mkdir -p "$ICON_DIR"
if [ -f "$REPO_DIR/openmobile-suite.svg" ]; then
    cp "$REPO_DIR/openmobile-suite.svg" "$ICON_DIR/$PKG_NAME.svg"
elif [ -f "$HOME/.local/share/icons/openmobile-suite.svg" ]; then
    cp "$HOME/.local/share/icons/openmobile-suite.svg" "$ICON_DIR/$PKG_NAME.svg"
else
    echo "ERROR: no se encontró el ícono SVG" >&2
    exit 1
fi

# 5. Documentación y licencia en /usr/share/doc/openmobile-suite.
DOC_DIR="$PKGROOT/usr/share/doc/$PKG_NAME"
mkdir -p "$DOC_DIR"
cp "$REPO_DIR/LICENSE" "$DOC_DIR/copyright" 2>/dev/null || true
cp "$REPO_DIR/README.md" "$DOC_DIR/README.md" 2>/dev/null || true
for d in docs/DEMO.md docs/RENDIMIENTO.md docs/INSTALACION.md docs/EMPAQUETADO.md docs/PLUGINS.md CHANGELOG.md CONTRIBUTING.md SECURITY.md; do
    if [ -f "$REPO_DIR/$d" ]; then
        cp "$REPO_DIR/$d" "$DOC_DIR/$(basename "$d")" 2>/dev/null || true
    fi
done

# 6. METADATA de debian (control + changelog + copyright) en DEBIAN/.
DEBIAN_META="$PKGROOT/DEBIAN"
mkdir -p "$DEBIAN_META"
cp "$DEBIAN_DIR/control" "$DEBIAN_META/control"
cp "$DEBIAN_DIR/changelog" "$DEBIAN_META/changelog"
cp "$DEBIAN_DIR/copyright" "$DEBIAN_META/copyright"

# Asegurar que control no termine en blanco y tenga newline final.
[ -s "$DEBIAN_META/control" ] || { echo "ERROR: control vacío" >&2; exit 1; }

# Permisos de directorios del paquete.
find "$PKGROOT" -type d -exec chmod 755 {} + 2>/dev/null || true
find "$PKGROOT/usr/bin" -type f -exec chmod 755 {} + 2>/dev/null || true
find "$PKGROOT/opt" -type f -exec chmod 644 {} + 2>/dev/null || true

# 7. Construir .deb con dpkg-deb (sin root, sin sudo).
fakeroot dpkg-deb --build "$PKGROOT" "$DIST_DIR/$DEB_NAME"

echo
echo "== .deb generado: $DIST_DIR/$DEB_NAME =="
ls -la "$DIST_DIR/$DEB_NAME"
