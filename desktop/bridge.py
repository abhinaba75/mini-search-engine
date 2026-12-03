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

# pywebview calls a ``js_api`` method on a worker thread. Its macOS backend
# hops to the main thread with AppHelper.callAfter and then blocks that worker
# on a semaphore without a timeout, so when the panel does not start the call
# never returns: the JavaScript promise never settles, the Browse button stays
# disabled, and no dialog is ever shown. The picker below shows NSOpenPanel
# itself, in-process, with bounded waits, so a failure is reported instead of
# hanging. Windows and Linux keep pywebview's dialog; macOS uses this panel
# first, then AppleScript, and reports an error instead of risking the
# timeout-free dialog.
_MAC_PANEL_START_TIMEOUT = 5.0
_MAC_PANEL_WAIT_TIMEOUT = 900.0

# ``choose folder`` needs no Automation permission and runs out of process, so
# it survives a run loop that will not schedule a panel. Its panel belongs to
# osascript, however, so on recent macOS it can appear behind the app; it is a
# fallback, not the primary chooser.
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
        return "1.1.2"


def _panel_is_visible(panel: Any) -> bool:
    """Whether a panel that raised is actually on screen."""
    try:
        return bool(panel.isVisible())
    except Exception:  # pragma: no cover - defensive
        return False


def _show_macos_open_panel(start: str) -> tuple[bool, str | None]:
    """Show the system folder panel in this process.

    Returns ``(handled, path)``. ``(True, None)`` means the user cancelled,
    while ``(False, None)`` means AppKit was unavailable or the panel never
    started, so the caller can try the next mechanism. The wait is bounded: a
    picker that cannot run must return an answer, never hang the bridge.
    """
    try:
        import threading

        import AppKit
        import Foundation
        from PyObjCTools import AppHelper
    except Exception as exc:  # pragma: no cover - PyObjC ships with pywebview
        logger.debug("AppKit is unavailable: %s", exc)
        return (False, None)

    started = threading.Event()
    finished = threading.Event()
    cancelled = threading.Event()
    state: dict[str, Any] = {"path": None, "shown": False}

    def show_panel() -> None:
        started.set()
        if cancelled.is_set():
            # The caller already fell back after the start timeout; a queued
            # callback must not open a second panel behind the first one.
            finished.set()
            return
        try:
            app = AppKit.NSApplication.sharedApplication()
            running = AppKit.NSRunningApplication.currentApplication()
            if app is not None and running is not None:
                # Without this the panel is owned by a background process and
                # macOS may place it behind the MiniSearch window.
                running.activateWithOptions_(AppKit.NSApplicationActivateIgnoringOtherApps)
            panel = AppKit.NSOpenPanel.openPanel()
            if panel is None:
                return
            panel.setCanChooseFiles_(False)
            panel.setCanChooseDirectories_(True)
            panel.setAllowsMultipleSelection_(False)
            panel.setCanCreateDirectories_(True)
            panel.setResolvesAliases_(True)
            panel.setTitle_("Choose a folder to index")
            panel.setPrompt_("Index")
            if start and Path(start).is_dir():
                panel.setDirectoryURL_(Foundation.NSURL.fileURLWithPath_(start))
            accepted = getattr(
                AppKit, "NSModalResponseOK", AppKit.NSFileHandlingPanelOKButton
            )
            try:
                response = panel.runModal()
            except Exception:
                logger.exception("The macOS folder panel could not be presented")
                # If it is on screen the user is looking at it, so report a
                # cancel; if it never appeared, let the next chooser run.
                state["shown"] = _panel_is_visible(panel)
                return
            state["shown"] = True
            if response == accepted:
                url = panel.URL()
                path = url.path() if url is not None else None
                if path:
                    state["path"] = str(path)
        except Exception:
            logger.exception("The native macOS folder panel failed")
        finally:
            finished.set()

    if AppKit.NSThread.isMainThread():
        show_panel()
    else:
        try:
            AppHelper.callAfter(show_panel)
        except Exception:
            logger.exception("Could not schedule the macOS folder panel")
            return (False, None)
        if not started.wait(_MAC_PANEL_START_TIMEOUT):
            cancelled.set()
            logger.warning(
                "The macOS folder panel did not start within %.0f seconds",
                _MAC_PANEL_START_TIMEOUT,
            )
            return (False, None)
        if not finished.wait(_MAC_PANEL_WAIT_TIMEOUT):
            logger.warning(
                "The macOS folder panel did not finish within %.0f seconds",
                _MAC_PANEL_WAIT_TIMEOUT,
            )
            return (True, None)

    if not state["shown"]:
        # The panel never appeared (for example an AppKit selector raised), so
        # the caller must try the next mechanism instead of reporting a cancel.
        return (False, None)
    return (True, state["path"])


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

    def _start_folder(self) -> str:
        """The folder the chooser should open in."""
        settings = self.settings_store.load()
        start = settings.last_folder or str(Path.home())
        return start if Path(start).is_dir() else str(Path.home())

    def _macos_choose_folder(self, start: str) -> str | None:
        """Run the system folder chooser through osascript.

        Returns ``""`` when the user cancels and ``None`` when the chooser could
        not run, so the caller can report the failure instead of opening a
        second panel.
        """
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

    def _webview_choose_folder(self, start: str = "") -> str | None:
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

        directory = start if start and Path(start).is_dir() else ""
        try:
            selected = self.window.create_file_dialog(
                dialog_type, directory=directory, allow_multiple=False
            )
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

        start = self._start_folder()
        if sys.platform == "darwin":
            handled, chosen = _show_macos_open_panel(start)
            if handled:
                logger.debug("Folder chosen through the native macOS panel")
                return self._accept_folder(chosen or "")

            chosen = self._macos_choose_folder(start)
            if chosen == "":
                return None
            if chosen:
                logger.debug("Folder chosen through osascript")
                return self._accept_folder(chosen)

            # pywebview's own dialog blocks the JS bridge thread without a
            # timeout on macOS, so it is not a fallback there. Say what
            # happened instead of returning the same value as a cancel.
            logger.warning("No macOS folder chooser could be opened")
            raise RuntimeError(
                "The folder chooser could not be opened. "
                "Type the folder path in the box instead."
            )

        return self._accept_folder(self._webview_choose_folder(start) or "")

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
        """An intentionally tiny About sheet that works without another window.

        The window is only 480x430, so the sheet uses a compact label/value
        grid, wraps long paths anywhere, and scrolls instead of clipping.
        """
        info = self.get_app_info()
        rows = "".join(
            f"<div><dt>{html.escape(str(key))}</dt><dd>{html.escape(str(value))}</dd></div>"
            for key, value in info.items()
            if key in {"version", "platform", "arch", "frozen", "data_dir", "license"}
        )
        return (
            "<!doctype html><meta charset='utf-8'>"
            "<style>"
            "html,body{margin:0;}"
            "body{background:#fbfaf5;color:#1b1a16;padding:24px 26px;box-sizing:border-box;"
            "font:14px/1.5 system-ui,-apple-system,'Segoe UI',sans-serif;overflow:auto;}"
            "h1{margin:0 0 6px;font:500 25px/1.2 Georgia,serif;letter-spacing:-.02em;}"
            "p{margin:0 0 18px;color:#4b473d;font-size:12.5px;}"
            "dl{display:grid;grid-template-columns:88px minmax(0,1fr);gap:7px 14px;margin:0;}"
            "dl>div{display:contents;}"
            "dt{margin:0;padding-top:2px;color:#6b665b;font-size:9.5px;font-weight:650;"
            "letter-spacing:.09em;text-transform:uppercase;}"
            "dd{margin:0;color:#3d3a33;font-size:12px;overflow-wrap:anywhere;}"
            "</style>"
            "<h1>MiniSearch</h1><p>Local, explainable note search. Nothing is uploaded.</p>"
            f"<dl>{rows}</dl>"
        )
