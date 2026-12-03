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


def _cmdclass() -> dict[str, type]:
    """Return a py2app command that tolerates project metadata.

    setuptools copies ``[project].dependencies`` from ``pyproject.toml`` into
    ``Distribution.install_requires``, and py2app refuses to build when that
    attribute is set. The dependencies are already installed and are bundled
    through ``packages``/``includes``, so clear the field for this command.
    """
    from py2app.build_app import py2app as py2app_command

    class Py2AppCommand(py2app_command):
        def finalize_options(self) -> None:
            self.distribution.install_requires = []
            super().finalize_options()

    return {"py2app": Py2AppCommand}


ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT, ROOT / "src"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from desktop import __version__  # noqa: E402  (after the sys.path setup)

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
        # anyio imports its event-loop backend by name at runtime, so py2app's
        # static module graph misses it and the frozen server fails on the
        # first threadpool call. Copy the whole package instead.
        "anyio",
        "pypdf",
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
        # The in-process folder panel talks to AppKit directly from
        # desktop.bridge, so pin every PyObjC module it imports.
        "AppKit",
        "PyObjCTools.AppHelper",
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
        "CFBundleShortVersionString": __version__,
        "CFBundleVersion": __version__,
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
    cmdclass=_cmdclass(),
    setup_requires=["py2app"],
)
