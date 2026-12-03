# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Windows and Linux.

macOS uses desktop/setup_py2app.py, following pywebview's platform split.
The frontend is data, not a Python package, so it is collected explicitly.
"""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).parent  # noqa: F821 - supplied by PyInstaller
PYWEBVIEW_DATAS, PYWEBVIEW_BINARIES, PYWEBVIEW_HIDDEN = collect_all("webview")
if sys.platform.startswith("linux"):
    try:
        QTPY_DATAS, QTPY_BINARIES, QTPY_HIDDEN = collect_all("qtpy")
    except Exception:
        QTPY_DATAS, QTPY_BINARIES, QTPY_HIDDEN = [], [], []
else:
    QTPY_DATAS, QTPY_BINARIES, QTPY_HIDDEN = [], [], []

datas = [
    (str(ROOT / "frontend"), "frontend"),
    (str(ROOT / "desktop" / "assets" / "sample_notes"), "sample_notes"),
    (str(ROOT / "LICENSES"), "LICENSES"),
    (str(ROOT / "LICENSE"), "."),
    (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
] + PYWEBVIEW_DATAS + QTPY_DATAS

binaries = PYWEBVIEW_BINARIES + QTPY_BINARIES

hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan.on",
    "watchdog.observers.polling",
    "pypdf",
] + PYWEBVIEW_HIDDEN + QTPY_HIDDEN

a = Analysis(  # noqa: F821 - supplied by PyInstaller
    [str(ROOT / "desktop" / "launch.py")],
    pathex=[str(ROOT), str(ROOT / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MiniSearch",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="MiniSearch",
)
