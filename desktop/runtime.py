"""Runtime composition shared by the desktop app and its self-test."""

from __future__ import annotations

import os
from typing import Any

from .paths import DesktopPaths
from .resources import frontend_dir
from .security import DesktopSecurityMiddleware


def build_runtime(paths: DesktopPaths, token: str) -> tuple[Any, Any]:
    """Create the engine and the secured ASGI application.

    The environment hook is set before importing ``search_engine.api`` because
    that module resolves its frontend directory at import time.
    """
    web_root = frontend_dir()
    os.environ["MINI_SEARCH_FRONTEND"] = str(web_root)

    from search_engine.api import create_app
    from search_engine.engine import MiniSearchEngine

    paths.index_dir.mkdir(parents=True, exist_ok=True)
    engine = MiniSearchEngine(paths.db_path)
    api = create_app(engine)
    secured = DesktopSecurityMiddleware(
        api,
        token=token,
        allowed_hosts=("127.0.0.1", "localhost"),
    )
    return engine, secured
