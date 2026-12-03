"""py2app configuration for macOS.

Run from the repository root on macOS:

    python desktop/setup_py2app.py py2app

The app bundle's Resources directory receives the frontend and sample corpus;
desktop/resources.py resolves them through RESOURCEPATH.
"""

# py2app imports are intentionally inside setup so this file remains importable
# on Linux for documentation and linting.
from __future__ import annotations

import sys
from pathlib import Path

from setuptools import setup

ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT, ROOT / "src"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

APP = [str(ROOT / "desktop" / "MiniSearch.py")]
RESOURCES = [
    str(ROOT / "frontend"),
    str(ROOT / "desktop" / "assets" / "sample_notes"),
    str(ROOT / "LICENSES"),
    str(ROOT / "LICENSE"),
    str(ROOT / "THIRD_PARTY_NOTICES.md"),
]

OPTIONS = {
    "argv_emulation": False,
    "packages": [
        "desktop",
        "search_engine",
        "uvicorn",
        "fastapi",
        "starlette",
        "pydantic",
        "watchdog",
        "charset_normalizer",
        "rapidfuzz",
        "webview",
    ],
    "includes": [
        "WebKit",
        "Foundation",
        "uvicorn.logging",
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.http.h11_impl",
        "uvicorn.lifespan.on",
    ],
    "resources": RESOURCES,
    "plist": {
        "CFBundleName": "MiniSearch",
        "CFBundleDisplayName": "MiniSearch",
        "CFBundleIdentifier": "io.github.abhinaba75.minisearch",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion": "1.0.0",
        "LSMinimumSystemVersion": "13.0",
        "NSHighResolutionCapable": True,
        "NSRequiresAquaSystemAppearance": False,
        "LSApplicationCategoryType": "public.app-category.productivity",
    },
    # Add desktop/assets/MiniSearch.icns and an "iconfile" entry before a
    # branded release. Py2app errors on a configured-but-missing icon.
    "strip": False,
    "semi_standalone": False,
}

setup(
    name="MiniSearch",
    app=APP,
    options={"py2app": OPTIONS},
    setup_requires=["py2app"],
)
