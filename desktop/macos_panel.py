"""The in-process macOS folder panel.

pywebview calls a ``js_api`` method on a worker thread, and its Cocoa backend
hops that call to the main thread only to block the worker on a semaphore with
no timeout. A panel that fails to start therefore never returns a result: the
JavaScript promise never settles, the Browse button stays disabled and no
dialog appears. Showing NSOpenPanel here, on the main thread and with bounded
waits, makes a failure return an answer instead of hanging.

The AppleScript ``choose folder`` command is deliberately not used: its panel
belongs to the osascript process, so recent macOS versions can place it behind
the app window, which looks exactly like a button that does nothing.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# A panel the main loop has not started means the loop is wedged; a panel that
# has started may stay open as long as the user browses.
PANEL_START_TIMEOUT = 5.0
PANEL_WAIT_TIMEOUT = 900.0


def _panel_is_visible(panel: Any) -> bool:
    """Whether a panel that raised is actually on screen."""
    try:
        return bool(panel.isVisible())
    except Exception:  # pragma: no cover - defensive
        return False


def show_folder_panel(start: str) -> tuple[bool, str | None]:
    """Show the system folder panel in this process.

    Returns ``(handled, path)``: ``(True, None)`` means the user cancelled and
    ``(False, None)`` means the panel never appeared, so the caller reports the
    failure rather than leaving a dead button.
    """
    try:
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
            # The caller already reported the start timeout; a queued callback
            # must not open a panel after the answer has been sent.
            finished.set()
            return
        try:
            app = AppKit.NSApplication.sharedApplication()
            running = AppKit.NSRunningApplication.currentApplication()
            if app is not None and running is not None:
                # Without this the panel belongs to a background process and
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
            accepted = getattr(AppKit, "NSModalResponseOK", None)
            if accepted is None:
                accepted = getattr(AppKit, "NSFileHandlingPanelOKButton", 1)
            try:
                response = panel.runModal()
            except Exception:
                logger.exception("The macOS folder panel could not be presented")
                # If it is on screen the user is looking at it, so report a
                # cancel; if it never appeared, let the caller report the error.
                state["shown"] = _panel_is_visible(panel)
                return
            state["shown"] = True
            if response == accepted:
                url = panel.URL()
                if url is None and hasattr(panel, "URLs"):
                    urls = panel.URLs()
                    url = urls[0] if urls else None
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
        if not started.wait(PANEL_START_TIMEOUT):
            cancelled.set()
            logger.warning(
                "The macOS folder panel did not start within %.1f seconds",
                PANEL_START_TIMEOUT,
            )
            return (False, None)
        if not finished.wait(PANEL_WAIT_TIMEOUT):
            logger.warning(
                "The macOS folder panel did not finish within %.0f seconds",
                PANEL_WAIT_TIMEOUT,
            )
            return (True, None)

    if not state["shown"]:
        # The panel never appeared (for example an AppKit selector raised), so
        # the caller must report the failure instead of a cancel.
        return (False, None)
    return (True, state["path"])
