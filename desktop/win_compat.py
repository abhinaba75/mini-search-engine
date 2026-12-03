"""Pytest shim for Windows CI.

The engine's test suite has two POSIX-oriented permission tests that call
``os.geteuid()`` while the module is being imported. Windows has no such
function. Returning 0 marks those tests as root cases, so pytest skips them
instead of failing collection; the desktop starter-corpus test still exercises
the engine on Windows.
"""

from __future__ import annotations

import os


def pytest_configure(config: object) -> None:
    if not hasattr(os, "geteuid"):
        os.geteuid = lambda: 0  # type: ignore[attr-defined]
