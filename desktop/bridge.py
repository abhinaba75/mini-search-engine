"""The small, explicit bridge between the webview and the operating system.

No arbitrary path ever crosses the bridge. Opening a note passes a document id
to the engine and the returned path is checked against the indexed root before
the OS is asked to open it.
"""

from __future__ import annotations

import html
import importlib.metadata
import logging
import os
import platform
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from .samples import add_runtime_edge_cases, copy_sample_notes
from .settings import SettingsStore

OpenPath = Callable[[Path], None]
RevealPath = Callable[[Path], None]

logger = logging.getLogger(__name__)

# ``choose folder`` needs no Automation permission and runs out of process, so
# it works even though the JS bridge calls this from a worker thread.
_MAC_FOLDER_SCRIPT = (
    "on run argv\n"
    "  try\n"
    '    set chosen to choose folder with prompt "Choose a folder to index" '
    "default location (POSIX file (item 1 of argv))\n"
    "    return POSIX path of chosen\n"
    "  on error number -128\n"
    '    return ""\n'
    "  end try\n"
    "end run\n"
)


def _default_open(path: Path) -> None:
    if sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    elif os.name == "nt":  # pragma: no cover - Windows-only branch
        os.startfile(str(path))  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", str(path)])


def _default_reveal(path: Path) -> None:
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(path)])
    elif os.name == "nt":  # pragma: no cover - Windows-only branch
        subprocess.Popen(["explorer", "/select,", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path.parent)])


def _app_version() -> str:
    try:
        return importlib.metadata.version("mini-search-engine")
    except importlib.metadata.PackageNotFoundError:
        return "1.1.1"


class DesktopBridge:
    """Methods exposed to JavaScript as ``window.pywebview.api``."""

    def __init__(
        self,
        *,
        engine: Any,
        settings_store: SettingsStore,
        sample_source: Path | None,
        data_dir: Path,
        log_path: Path,
        app_version: str = "",
        open_func: OpenPath | None = None,
        reveal_func: RevealPath | None = None,
    ):
        self.engine = engine
        self.settings_store = settings_store
        self.sample_source = sample_source
        self.data_dir = Path(data_dir)
        self.log_path = Path(log_path)
        self.app_version = app_version or _app_version()
        self.window: Any | None = None
        self.about_window: Any | None = None
        self._open = open_func or _default_open
        self._reveal = reveal_func or _default_reveal

    # ------------------------------------------------------------- bootstrap
    def get_bootstrap(self) -> dict[str, Any]:
        """Return the initial settings and a ready-to-index sample folder."""
        settings = self.settings_store.load()
        sample = self.sample_folder()
        return {
            "last_folder": settings.last_folder,
            "sample_folder": sample or "",
            "version": self.app_version,
            "data_dir": str(self.data_dir),
        }

    def remember_folder(self, folder: str) -> dict[str, Any]:
        if not isinstance(folder, str):
            return {"ok": False, "error": "Folder must be a path string."}
        folder = folder.strip()
        if not folder:
            return {"ok": False, "error": "Folder path is empty."}
        try:
            self.settings_store.remember_folder(folder)
        except OSError as exc:
            return {"ok": False, "error": f"Could not remember folder: {exc}"}
        return {"ok": True}

    # ---------------------------------------------------------------- native
    def _accept_folder(self, path: str) -> str | None:
        if not path or not Path(path).is_dir():
            return None
        try:
            self.settings_store.remember_folder(path)
        except OSError:
            pass
        return path

    def _macos_choose_folder(self) -> str | None:
        """Run the system folder chooser through osascript.

        Returns ``""`` when the user cancels and ``None`` when the chooser could
        not run, so the caller can fall back to the webview dialog.
        """
        settings = self.settings_store.load()
        start = settings.last_folder or str(Path.home())
        if not Path(start).is_dir():
            start = str(Path.home())

        try:
            completed = subprocess.run(
                ["osascript", "-e", _MAC_FOLDER_SCRIPT, start],
                capture_output=True,
                text=True,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            logger.warning("macOS folder chooser could not start: %s", exc)
            return None
        if completed.returncode != 0:
            logger.warning(
                "macOS folder chooser exited with status %s", completed.returncode
            )
            return None
        path = completed.stdout.strip()
        return os.path.normpath(path) if path else ""

    def _webview_choose_folder(self) -> str | None:
        import webview

        if self.window is None:
            return None

        try:
            from webview import FileDialog  # type: ignore[attr-defined]

            dialog_type = FileDialog.FOLDER
        except (ImportError, AttributeError):
            dialog_type = getattr(webview, "FOLDER_DIALOG", None)
        if dialog_type is None:
            return None

        try:
            selected = self.window.create_file_dialog(dialog_type, allow_multiple=False)
        except TypeError:
            selected = self.window.create_file_dialog(dialog_type)

        if not selected:
            return None
        path = selected[0] if isinstance(selected, (list, tuple)) else selected
        return str(path)

    def pick_folder(self) -> str | None:
        """Open the native folder picker. Returns a path or ``None``."""
        if self.window is None:
            return None

        if sys.platform == "darwin":
            chosen = self._macos_choose_folder()
            if chosen == "":
                return None
            if chosen:
                logger.debug("Folder chosen through osascript")
                return self._accept_folder(chosen)
            logger.debug("Falling back to the webview folder dialog")

        return self._accept_folder(self._webview_choose_folder() or "")

    def sample_folder(self) -> str | None:
        """Create the bundled sample corpus in the user data directory."""
        target = self.data_dir / "sample_notes"
        if target.is_dir() and any(target.iterdir()):
            return str(target)
        if not (self.sample_source and self.sample_source.is_dir()):
            return None
        try:
            copy_sample_notes(self.sample_source, target)
            add_runtime_edge_cases(target)
        except OSError:
            return None
        return str(target) if target.is_dir() else None

    # ----------------------------------------------------------- note action
    def _safe_document_path(self, doc_id: Any) -> Path | None:
        try:
            numeric_id = int(doc_id)
        except (TypeError, ValueError):
            return None

        document = self.engine.get_document(numeric_id)
        if document is None:
            return None
        stats = self.engine.get_stats()
        if stats is None or not getattr(stats, "folder_path", ""):
            return None
        try:
            root = Path(stats.folder_path).expanduser().resolve(strict=True)
            path = Path(document.path).expanduser().resolve(strict=True)
        except (OSError, RuntimeError):
            return None
        if not path.is_relative_to(root) or not path.is_file():
            return None
        return path

    def open_document(self, doc_id: Any) -> dict[str, Any]:
        path = self._safe_document_path(doc_id)
        if path is None:
            return {"ok": False, "error": "That note is not inside the indexed folder."}
        try:
            self._open(path)
        except (OSError, subprocess.SubprocessError) as exc:
            return {"ok": False, "error": f"Could not open the note: {exc}"}
        return {"ok": True}

    def reveal_document(self, doc_id: Any) -> dict[str, Any]:
        path = self._safe_document_path(doc_id)
        if path is None:
            return {"ok": False, "error": "That note is not inside the indexed folder."}
        try:
            self._reveal(path)
        except (OSError, subprocess.SubprocessError) as exc:
            return {"ok": False, "error": f"Could not show the note: {exc}"}
        return {"ok": True}

    # -------------------------------------------------------------- app info
    def get_app_info(self) -> dict[str, Any]:
        frozen = bool(getattr(sys, "frozen", False))
        if frozen and os.environ.get("RESOURCEPATH"):
            frozen_mode = "py2app"
        elif frozen:
            frozen_mode = "pyinstaller"
        else:
            frozen_mode = "source"
        return {
            "name": "MiniSearch",
            "version": self.app_version,
            "platform": platform.system(),
            "release": platform.release(),
            "arch": platform.machine(),
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "frozen": frozen_mode,
            "data_dir": str(self.data_dir),
            "log_file": str(self.log_path),
            "license": "MIT",
        }

    def show_about(self) -> dict[str, Any]:
        """Show the pre-created About window from a native menu callback."""
        if self.about_window is None:
            return {"ok": False, "error": "The About window is unavailable."}
        try:
            self.about_window.show()
        except Exception as exc:  # pragma: no cover - native UI backend
            return {"ok": False, "error": f"Could not show About: {exc}"}
        return {"ok": True}

    def open_logs(self) -> dict[str, Any]:
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self._open(self.log_path.parent)
        except (OSError, subprocess.SubprocessError) as exc:
            return {"ok": False, "error": f"Could not open logs: {exc}"}
        return {"ok": True}

    def about_html(self) -> str:
        """An intentionally tiny About sheet that works without another window."""
        info = self.get_app_info()
        rows = "".join(
            f"<dt>{html.escape(str(key))}</dt><dd>{html.escape(str(value))}</dd>"
            for key, value in info.items()
            if key in {"version", "platform", "arch", "frozen", "data_dir", "license"}
        )
        return (
            "<section style='font-family:system-ui;padding:28px;color:#1b1a16;background:#fbfaf5'>"
            "<h1 style='font-family:Georgia,serif;font-weight:500'>MiniSearch</h1>"
            "<p>Local, explainable note search. Nothing is uploaded.</p>"
            f"<dl>{rows}</dl>"
            "</section>"
        )
