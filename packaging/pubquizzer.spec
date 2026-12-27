# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Pubquizzer desktop binary (step 7, D35).

Builds the onedir layout by default; set ``PUBQUIZZER_ONEFILE=1`` for a
single-file bundle (both layouts ship, step 7 decision). Run from the
repository root after ``pip install -e ".[ui,packaging]"``::

    pyinstaller packaging/pubquizzer.spec --distpath dist/onedir --workpath build

The release workflow (.github/workflows/packaging.yml) does exactly this on
Windows and Linux, smoke-tests the binary, then packages zip/tar.gz/AppImage.
"""

import os

# SPEC is provided by PyInstaller when the spec is executed.
HERE = os.path.dirname(os.path.abspath(SPEC))  # noqa: F821
ROOT = os.path.abspath(os.path.join(HERE, ".."))
ONEFILE = os.environ.get("PUBQUIZZER_ONEFILE", "") == "1"

a = Analysis(
    [os.path.join(HERE, "entry.py")],
    pathex=[os.path.join(ROOT, "src")],
    binaries=[],
    datas=[],
    # main() imports the UI lazily; keep it in the graph even if the
    # static analysis ever misses the function-level import.
    hiddenimports=["pubquizzer.ui.app"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

if ONEFILE:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        name="pubquizzer",
        console=False,  # desktop app (D13); CLI stays available from source
        strip=False,
        upx=False,
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        exclude_binaries=True,
        name="pubquizzer",
        console=False,
        strip=False,
        upx=False,
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        name="pubquizzer",
    )
