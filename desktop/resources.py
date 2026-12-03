"""Find bundled files in source, PyInstaller and py2app layouts.

``api.py`` computes its frontend path at import time, so the desktop launcher
sets ``MINI_SEARCH_FRONTEND`` before importing the API. This module is the one
place that knows about the three possible asset locations.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _frozen_root() -> Path | None:
    """Return the resource root used by py2app or PyInstaller."""
    if not getattr(sys, "frozen", False):
        return None

    resource_path = os.environ.get("RESOURCEPATH")
    if resource_path:
        return Path(resource_path).expanduser()

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(sys.executable).resolve().parent


def _candidates(name: str, env_var: str) -> list[Path]:
    candidates: list[Path] = []
    override = os.environ.get(env_var)
    if override:
        candidates.append(Path(override).expanduser())
    frozen = _frozen_root()
    if frozen is not None:
        candidates.append(frozen / name)
    candidates.append(Path(__file__).resolve().parents[1] / name)
    return candidates


def frontend_dir() -> Path:
    """Return the zero-build frontend directory or raise a useful error."""
    for candidate in _candidates("frontend", "MINI_SEARCH_FRONTEND"):
        if (candidate / "index.html").is_file():
            return candidate.resolve()
    searched = "\n  ".join(str(path) for path in _candidates("frontend", "MINI_SEARCH_FRONTEND"))
    raise FileNotFoundError(
        "MiniSearch could not find its web interface. Searched:\n  " + searched
    )


def demo_notes_dir() -> Path | None:
    """Return a bundled sample corpus when it exists.

    The repository's rich, git-ignored ``demo_notes`` corpus wins in a source
    checkout. Frozen builds carry the smaller, sanitized
    ``desktop/assets/sample_notes`` corpus, which avoids packaging unreadable
    files and dangling symlinks while still exercising folder-health skips.
    """
    for candidate in _candidates("demo_notes", "MINI_SEARCH_DEMO_NOTES"):
        if candidate.is_dir() and any(candidate.iterdir()):
            return candidate.resolve()
    for candidate in _candidates("sample_notes", "MINI_SEARCH_SAMPLE_NOTES"):
        if candidate.is_dir() and any(candidate.iterdir()):
            return candidate.resolve()
    bundled = Path(__file__).resolve().parent / "assets" / "sample_notes"
    if bundled.is_dir() and any(bundled.iterdir()):
        return bundled.resolve()
    return None

