# -*- mode: python ; coding: utf-8 -*-

# PyInstaller spec para OpenMobile Suite (Linux, dentro del AppImage).
#
# Construir con: pyinstaller --noconfirm --clean packaging/linux/openmobile-suite.spec
#
# Genera: dist/openmobile-suite/openmobile-suite (+ carpeta _internal)
# El AppImage empaqueta ese bundle completo (Python + PySide6 + QtPdf).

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
    console=False,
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
