"""Debounced watchdog folder observer.

A burst of filesystem events (editors often write, rename and chmod in quick
succession) collapses into one incremental re-index 1.2 seconds after the last
event.  Attribute-only churn is harmless: the incremental scan compares
SHA-256 hashes and reports those files as unchanged.
"""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Callable, Iterable

logger = logging.getLogger(__name__)

DEFAULT_DEBOUNCE_SECONDS = 1.2

_IGNORED_DIRS = frozenset(
    {".git", ".hg", ".svn", "__pycache__", ".venv", "node_modules", ".pytest_cache"}
)
_IGNORED_SUFFIXES = (
    ".swp",
    ".swx",
    ".tmp",
    ".temp",
    ".part",
    ".crdownload",
    ".db-wal",
    ".db-shm",
    ".db-journal",
)
_IGNORED_NAMES = frozenset({".DS_Store", "4913"})


def _ignored(
    path: str,
    root: str | None = None,
    ignored_paths: Iterable[str | os.PathLike[str]] = (),
) -> bool:
    if path and ignored_paths:
        candidate = os.path.normcase(os.path.abspath(path))
        for ignored in ignored_paths:
            if candidate == os.path.normcase(os.path.abspath(os.fspath(ignored))):
                return True
    name = os.path.basename(path)
    if name in _IGNORED_NAMES or name.startswith(".") or name.startswith("~$"):
        return True
    if name.endswith(_IGNORED_SUFFIXES):
        return True
    # Match the scan rules: a named build directory or any hidden directory in
    # the path is out of scope, so a change inside one cannot need a re-index.
    # Ignore only path parts below the watched root: the root itself may live
    # under a hidden folder such as ~/.notes, and that must not silence events.
    normalized = path.replace("\\", "/")
    if root is not None:
        root_abs = os.path.abspath(root).replace("\\", "/").rstrip("/")
        path_abs = os.path.abspath(path).replace("\\", "/")
        if path_abs == root_abs:
            normalized = ""
        elif path_abs.startswith(root_abs + "/"):
            normalized = path_abs[len(root_abs) + 1 :]
    parts = normalized.split("/")
    return any(part in _IGNORED_DIRS or part.startswith(".") for part in parts)


def _event_paths(event: object) -> list[str]:
    paths = [str(getattr(event, "src_path", "") or "")]
    destination = getattr(event, "dest_path", "")
    if destination:
        paths.append(str(destination))
    return [path for path in paths if path]


def _should_reindex(
    event: object,
    root: str | None = None,
    ignored_paths: Iterable[str | os.PathLike[str]] = (),
) -> bool:
    event_type = getattr(event, "event_type", "")
    if event_type not in {"created", "modified", "deleted", "moved"}:
        return False
    if getattr(event, "is_directory", False) and event_type == "modified":
        return False
    paths = _event_paths(event)
    if not paths:
        return False
    return any(
        not _ignored(path, root=root, ignored_paths=ignored_paths)
        for path in paths
    )


class FolderWatcher:
    """Watch one folder and call ``callback`` once per debounced burst."""

    def __init__(
        self,
        folder: str,
        callback: Callable[[], None],
        *,
        debounce_seconds: float = DEFAULT_DEBOUNCE_SECONDS,
        ignored_paths: Iterable[str | os.PathLike[str]] = (),
    ) -> None:
        self.folder = folder
        self.callback = callback
        self.debounce_seconds = debounce_seconds
        self.ignored_paths = tuple(
            os.path.normcase(os.path.abspath(os.fspath(path)))
            for path in ignored_paths
        )
        self._observer = None
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()
        self._active = False

    @property
    def active(self) -> bool:
        return self._active and self._observer is not None

    def start(self) -> bool:
        if self._active:
            return True
        if not os.path.isdir(self.folder):
            return False
        try:
            from watchdog.observers import Observer
        except ImportError:  # pragma: no cover - declared dependency
            logger.warning("watchdog is not installed; live re-indexing is unavailable")
            return False

        from watchdog.events import FileSystemEvent, FileSystemEventHandler

        watcher = self

        class _Handler(FileSystemEventHandler):
            def on_any_event(self, event: FileSystemEvent) -> None:
                if not _should_reindex(
                    event,
                    root=watcher.folder,
                    ignored_paths=watcher.ignored_paths,
                ):
                    return
                watcher._schedule()

        try:
            observer = Observer()
            observer.schedule(_Handler(), self.folder, recursive=True)
            observer.daemon = True
            observer.start()
        except Exception:  # noqa: BLE001 - a watcher must never crash the app
            logger.exception("Could not start the folder watcher for %s", self.folder)
            return False

        self._observer = observer
        self._active = True
        return True

    def _schedule(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            timer = threading.Timer(self.debounce_seconds, self._fire)
            timer.daemon = True
            self._timer = timer
            timer.start()

    def _fire(self) -> None:
        with self._lock:
            self._timer = None
            if not self._active:
                return
        try:
            self.callback()
        except Exception:  # noqa: BLE001 - background work must be contained
            logger.exception("Debounced re-index failed for %s", self.folder)

    def stop(self) -> None:
        with self._lock:
            self._active = False
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
        observer = self._observer
        self._observer = None
        if observer is not None:
            try:
                observer.stop()
                observer.join(timeout=3.0)
            except Exception:  # noqa: BLE001 - shutdown is best effort
                logger.exception("Could not stop the folder watcher cleanly")
