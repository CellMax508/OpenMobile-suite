# -*- mode: python ; coding: utf-8 -*-

# PyInstaller spec para OpenMobile Suite (Windows 10/11).
#
# Construir con: pyinstaller packaging/windows/openmobile-suite.spec
# (o con scripts/build_windows.ps1 que invoca PyInstaller).
#
# Genera: dist/openmobile-suite/openmobile-suite.exe
#   ZIP resultante: OpenMobileSuite-<version>-windows-x64.zip
#
# Nota: el ícono .ico debe generarse a partir de openmobile-suite.svg.
# Mientras tanto, se omite (--icon sin valor) y PyInstaller usa su ícono por defecto.
# Ver docs/WINDOWS_LEGACY.md para el plan de Win7/8 (no esta versión).

import sys
import os
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

block_cipher = None

# Colección de submódulos de PySide6 necesarios (QtPdf incluido).
hiddenimports = [
    "PySide6",
    "PySide6.QtCore",
    "PySide6.QtGui",
    "PySide6.QtWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "openmobile",
    "openmobile.core",
    "openmobile.core.platform_support",
    "openmobile.core.storage",
    "openmobile.core.device",
    "openmobile.adapters",
    "openmobile.adapters.commands",
    "openmobile.adapters.adb_adapter",
    "openmobile.adapters.fastboot_adapter",
    "openmobile.adapters.sqlite_adapter",
    "openmobile.adapters.usb_interface",
    "openmobile.adapters.usb_windows",
    "openmobile.adapters.usb_adapter",
    "openmobile.services",
    "openmobile.services.device_service",
    "openmobile.services.audit_service",
    "openmobile.services.config_service",
    "openmobile.services.home_service",
    "openmobile.plugins",
    "openmobile.plugins.manager",
    "sqlite3",
]

# Archivos de datos a incluir: licencia, README, migraciones SQL, ícono.
a = Analysis(
    ["openmobile/__main__.py"],
    pathex=["."],
    binaries=[],
    datas=[
        ("LICENSE", "."),
        ("README.md", "."),
        ("openmobile-suite.svg", "."),
        ("scripts/migrate_*.sql", "scripts"),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    zipfiles=[],
    a.datas,
    [],
    name="openmobile-suite",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,           # sin consola (app GUI de escritorio)
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="packaging/windows/openmobile-suite.ico",
    version="0.1.0",
)

app = BUNDLE(
    exe,
    name="openmobile-suite.app",
    icon=None,
    bundle_identifier=None,
)
