"""Native menus for the desktop window."""

from __future__ import annotations

from typing import Any


def build_menu(window: Any, bridge: Any) -> list[Any]:
    """Build native menus when the backend exposes pywebview's menu API."""
    try:
        from webview.menu import Menu, MenuAction, MenuSeparator
    except Exception:  # pragma: no cover - older/unsupported backend
        return []

    def open_folder() -> None:
        window.evaluate_js("document.getElementById('pick-folder-btn').click()")

    def reindex() -> None:
        window.evaluate_js("document.getElementById('index-form').requestSubmit()")

    def toggle_watch() -> None:
        window.evaluate_js("document.getElementById('watcher-toggle').click()")

    def about() -> None:
        # The About window is created hidden before webview.start(); showing a
        # pre-created window is safe from a native menu callback. Calling
        # webview.create_window() here would usually be ignored on the main
        # thread after the event loop has started.
        bridge.show_about()

    file_menu = Menu(
        "File",
        [
            MenuAction("Open Folder…", open_folder),
            MenuAction("Re-index Folder", reindex),
            MenuAction("Toggle Watch Folder", toggle_watch),
            MenuSeparator(),
            MenuAction("Quit MiniSearch", window.destroy),
        ],
    )
    help_menu = Menu(
        "Help",
        [
            MenuAction("Open Log Folder", bridge.open_logs),
            MenuAction("About MiniSearch", about),
        ],
    )
    return [file_menu, help_menu]
