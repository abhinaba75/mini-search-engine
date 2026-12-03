"""Per-user paths for the desktop app.

The index must never live inside the application bundle. ``--data-dir`` and
``MINI_SEARCH_DATA_DIR`` provide a portable/test override; all other paths are
derived from that one directory so a portable build stays self-contained.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:  # platformdirs is a desktop dependency, with a stdlib fallback for tests.
    from platformdirs import user_config_dir, user_data_dir, user_log_dir
except ImportError:  # pragma: no cover - exercised only in an incomplete env
    user_config_dir = user_data_dir = user_log_dir = None


APP_NAME = "MiniSearch"


@dataclass(frozen=True)
class DesktopPaths:
    data_dir: Path
    config_dir: Path
    log_dir: Path
    db_path: Path
    settings_path: Path
    log_path: Path
    webview_storage_dir: Path
    lock_path: Path

    @property
    def index_dir(self) -> Path:
        return self.db_path.parent


def _platform_dir(kind: str) -> Path:
    funcs = {
        "data": user_data_dir,
        "config": user_config_dir,
        "log": user_log_dir,
    }
    func = funcs[kind]
    if func is not None:
        return Path(func(APP_NAME, appauthor=False, roaming=False))
    if kind == "config":
        return Path.home() / ".config" / APP_NAME
    if kind == "log":
        return Path.home() / ".local" / "state" / APP_NAME / "logs"
    return Path.home() / ".local" / "share" / APP_NAME


def resolve_paths(data_dir: str | os.PathLike[str] | None = None) -> DesktopPaths:
    """Resolve all runtime paths, creating no directories as a side effect."""
    override = data_dir or os.environ.get("MINI_SEARCH_DATA_DIR")
    if override:
        root = Path(override).expanduser().resolve()
        data = config = log = root
    else:
        data = _platform_dir("data").expanduser()
        config = _platform_dir("config").expanduser()
        log = _platform_dir("log").expanduser()

    return DesktopPaths(
        data_dir=data,
        config_dir=config,
        log_dir=log,
        db_path=data / "index.db",
        settings_path=config / "settings.json",
        log_path=log / "minisearch.log",
        webview_storage_dir=data / "webview",
        lock_path=data / "instance.lock",
    )


def ensure_app_dirs(paths: DesktopPaths) -> None:
    for directory in (
        paths.data_dir,
        paths.config_dir,
        paths.log_dir,
        paths.webview_storage_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)
