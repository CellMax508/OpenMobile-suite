#!/usr/bin/env bash
# scripts/build_rpm.sh — Construye el paquete .rpm de OpenMobile Suite (Fedora / openSUSE).
#
# Requisitos (sistema):
#   rpmbuild, rpmdevtools (opcional pero recomendado)
#
# Produce: dist/openmobile-suite-0.1.0-1.noarch.rpm
#
# El .rpm NO empaqueta el .venv. El launcher ejecuta python3 del sistema
# sobre el código instalado en /opt/openmobile-suite.
#
# Estado: se construye en el job `rpm` de CI; falta validación local con rpmbuild.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PACKAGING_DIR="$REPO_DIR/packaging"
RPM_SPEC="$PACKAGING_DIR/rpm/openmobile-suite.spec"
DIST_DIR="$REPO_DIR/dist"
RPM_BUILD_ROOT="$REPO_DIR/.build_rpm_staging"

VERSION="0.1.0"
RELEASE="1"
PKG_NAME="openmobile-suite"

echo "== Construyendo .rpm nativo de $PKG_NAME v$VERSION =="
echo "Repo: $REPO_DIR"

# Verificar que el spec existe.
if [ ! -f "$RPM_SPEC" ]; then
    echo "ERROR: no se encontró el spec RPM en $RPM_SPEC" >&2
    exit 1
fi

# Limpieza previa.
rm -rf "$RPM_BUILD_ROOT" "$DIST_DIR/${PKG_NAME}-${VERSION}-${RELEASE}.noarch.rpm"
mkdir -p "$DIST_DIR"

# Estructura de fuentes para rpmbuild (SOURCES + SPECS).
RPMBUILD="$RPM_BUILD_ROOT/rpmbuild"
mkdir -p "$RPMBUILD"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}

# Copiar el spec.
cp "$RPM_SPEC" "$RPMBUILD/SPECS/openmobile-suite.spec"

# Crear tarball de fuentes (sin .venv, sin __pycache__, sin build artifacts).
SOURCE_TAR="$RPMBUILD/SOURCES/${PKG_NAME}-${VERSION}.tar.gz"
tar --exclude='.venv' --exclude='.git' --exclude='__pycache__' \
    --exclude='*.pyc' --exclude='.pytest_cache' --exclude='.mypy_cache' \
    --exclude='.ruff_cache' --exclude='build' --exclude='dist' \
    --exclude='*.egg-info' --exclude='*.deb' --exclude='*.rpm' \
    --exclude='*.zip' --exclude='*.AppImage' --exclude='.build_deb_staging' \
    --exclude='.build_rpm_staging' --exclude='.appimage_staging' \
    --transform "s,^\.,${PKG_NAME}-${VERSION}," \
    -czf "$SOURCE_TAR" -C "$REPO_DIR" .

# Construir el .rpm con rpmbuild (sin root si se usa --define _topdir).
rpmbuild --define "_topdir $RPMBUILD" \
    --define "_version $VERSION" \
    --define "_release $RELEASE" \
    -bb "$RPMBUILD/SPECS/openmobile-suite.spec"

# Copiar el resultado a dist/.
RPMS_FOUND=$(find "$RPMBUILD/RPMS" -name "*.rpm" 2>/dev/null || true)
if [ -z "$RPMS_FOUND" ]; then
    echo "ERROR: no se generó ningún .rpm" >&2
    exit 1
fi

for rpm in $RPMS_FOUND; do
    cp "$rpm" "$DIST_DIR/"
done

# Limpiar staging de rpmbuild (opcional: conservar para inspección).
# rm -rf "$RPM_BUILD_ROOT"

echo
echo "== .rpm generado en $DIST_DIR/ =="
ls -la "$DIST_DIR"/*.rpm
