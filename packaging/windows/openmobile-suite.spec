# -*- mode: python ; coding: utf-8 -*-

# PyInstaller spec para OpenMobile Suite (Windows 10/11).
#
# Construir con: pyinstaller --noconfirm --clean packaging/windows/openmobile-suite.spec
# (o con scripts/build_windows.ps1 que invoca PyInstaller).
#
# Genera: dist/openmobile-suite/openmobile-suite.exe (+ carpeta _internal)
#   ZIP resultante: OpenMobileSuite-<version>-windows-x64.zip
#
# Ver docs/WINDOWS_LEGACY.md para el plan de Win7/8 (no esta versión).

import os

from PyInstaller.utils.hooks import collect_submodules

REPO = os.path.abspath(os.path.join(SPECPATH, "..", ".."))

hiddenimports = collect_submodules("openmobile") + [
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
]

a = Analysis(
    [os.path.join(REPO, "openmobile", "__main__.py")],
    pathex=[REPO],
    binaries=[],
    datas=[
        (os.path.join(REPO, "LICENSE"), "."),
        (os.path.join(REPO, "README.md"), "."),
        (os.path.join(REPO, "openmobile-suite.svg"), "."),
        (os.path.join(REPO, "scripts", "migrate_*.sql"), "scripts"),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="openmobile-suite",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,           # sin consola (app GUI de escritorio)
    disable_windowed_traceback=False,
    icon=os.path.join(REPO, "packaging", "windows", "openmobile-suite.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="openmobile-suite",
)
