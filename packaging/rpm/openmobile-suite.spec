# Spec RPM para OpenMobile Suite (Fedora / openSUSE).
# Construir con: rpmbuild -bb openmobile-suite.spec

%global pkg_name openmobile-suite
%global version 0.2.0
%global release 1%{?dist}

Name:    %{pkg_name}
Version: %{version}
Release: %{release}
Summary: Suite de diagnóstico, firmware y servicio técnico para dispositivos móviles Android

License: GPL-3.0-only
URL: https://github.com/CellMax508/OpenMobile-suite
Source0: %{pkg_name}-%{version}.tar.gz
BuildArch: noarch

# Dependencias de runtime (Fedora/RHEL nombres de paquetes).
Requires: python3 >= 3.13
Requires: python3-pyside6
Requires: python3-pyside6-qtwidgets
Requires: python3-pyside6-qtgui
Requires: python3-pyside6-qtpdf
Requires: python3-pyudev
Requires: python3-six
Recommends: adb
Recommends: fastboot

%description
OpenMobile Suite es una aplicación de escritorio para diagnóstico, gestión de
firmware, backup de datos y servicio técnico de dispositivos móviles Android.
Escrita en Python 3.13 con PySide6 (Qt 6) y SQLite. Ejecuta como usuario normal.
No usa Electron, ni QtWebEngine, ni Docker.

%prep
%setup -q

%build
# No hay paso de compilación (código Python interpretado).
: # no-op

%install
# Código Python en /opt/openmobile-suite.
install -d -m 0755 %{buildroot}/opt/%{pkg_name}
cp -a openmobile %{buildroot}/opt/%{pkg_name}/openmobile
cp pyproject.toml %{buildroot}/opt/%{pkg_name}/pyproject.toml 2>/dev/null || true
cp README.md %{buildroot}/opt/%{pkg_name}/README.md 2>/dev/null || true
cp LICENSE %{buildroot}/opt/%{pkg_name}/LICENSE 2>/dev/null || true

# Migraciones SQL.
install -d -m 0755 %{buildroot}/opt/%{pkg_name}/scripts
cp scripts/migrate_*.sql %{buildroot}/opt/%{pkg_name}/scripts/

# Eliminar cachés de Python.
find %{buildroot}/opt/%{pkg_name} -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
find %{buildroot}/opt/%{pkg_name} -name '*.pyc' -delete 2>/dev/null || true

# Lanzador /usr/bin/openmobile-suite.
install -d -m 0755 %{buildroot}/usr/bin
cat > %{buildroot}/usr/bin/%{pkg_name} <<'LAUNCHER'
#!/usr/bin/env bash
export PYTHONPATH="/opt/%{pkg_name}:${PYTHONPATH:-}"
exec /usr/bin/python3 -m openmobile "$@"
LAUNCHER
chmod 0755 %{buildroot}/usr/bin/%{pkg_name}

# .desktop en /usr/share/applications.
install -d -m 0755 %{buildroot}/usr/share/applications
cat > %{buildroot}/usr/share/applications/%{pkg_name}.desktop <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=OpenMobile Suite
GenericName=Suite de diagnóstico y servicio técnico móvil
Comment=Diagnóstico, firmware, datos y servicio técnico de dispositivos Android
Exec=/usr/bin/%{pkg_name}
Icon=%{pkg_name}
Terminal=false
Categories=Utility;System;
Keywords=android;adb;fastboot;firmware;diagnostic;service;
StartupNotify=true
DESKTOP
chmod 0644 %{buildroot}/usr/share/applications/%{pkg_name}.desktop

# Ícono SVG.
install -d -m 0755 %{buildroot}/usr/share/icons/hicolor/scalable/apps
install -m 0644 openmobile-suite.svg %{buildroot}/usr/share/icons/hicolor/scalable/apps/%{pkg_name}.svg 2>/dev/null || true

# Documentación y licencia.
install -d -m 0755 %{buildroot}/usr/share/doc/%{pkg_name}
cp LICENSE %{buildroot}/usr/share/doc/%{pkg_name}/copyright 2>/dev/null || true
cp README.md %{buildroot}/usr/share/doc/%{pkg_name}/README.md 2>/dev/null || true
for doc in docs/DEMO.md docs/RENDIMIENTO.md docs/INSTALACION.md docs/EMPAQUETADO.md docs/PLUGINS.md CHANGELOG.md CONTRIBUTING.md SECURITY.md; do
    [ -f "$doc" ] && cp "$doc" %{buildroot}/usr/share/doc/%{pkg_name}/ 2>/dev/null || true
done

# Permisos.
find %{buildroot} -type d -exec chmod 0755 {} + 2>/dev/null || true
find %{buildroot}/usr/bin -type f -exec chmod 0755 {} + 2>/dev/null || true
find %{buildroot}/opt -type f -exec chmod 0644 {} + 2>/dev/null || true

%clean
rm -rf %{buildroot}

%files
%license LICENSE
/opt/%{pkg_name}
/usr/bin/%{pkg_name}
/usr/share/applications/%{pkg_name}.desktop
/usr/share/icons/hicolor/scalable/apps/%{pkg_name}.svg
/usr/share/doc/%{pkg_name}/

%changelog
* Mon Dec 21 2026 OpenMobile Suite contributors <openmobile-suite@users.noreply.github.com> - 0.2.0-1
- Sección Recuperación para Android e iOS, con backends ADB, fastboot, EDL,
  Heimdall y guía oficial; confirmación tipada, SHA-256 y auditoría.
* Sat Dec 20 2025 OpenMobile Suite contributors <openmobile-suite@users.noreply.github.com> - 0.1.0-1
- Primer paquete .rpm de OpenMobile Suite.
