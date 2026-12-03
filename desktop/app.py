"""MiniSearch Desktop composition root.

Run from a checkout:

    python -m desktop.app

Run a frozen build's diagnostic without opening a window:

    MiniSearch --self-test
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import os
import secrets
import sys
from typing import Any

from . import __version__
from .bridge import DesktopBridge
from .logging_setup import configure_logging
from .menu import build_menu
from .paths import DesktopPaths, ensure_app_dirs, resolve_paths
from .resources import demo_notes_dir
from .runtime import build_runtime
from .selftest import run_self_test
from .server import ServerHandle, start_server
from .settings import SettingsStore
from .single_instance import InstanceLock

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="minisearch-desktop",
        description="MiniSearch desktop: local, explainable note search.",
    )
    parser.add_argument("--self-test", action="store_true", help="start, probe, and stop without a window")
    parser.add_argument("--data-dir", help="portable data directory override")
    parser.add_argument("--debug", action="store_true", help="verbose desktop logging")
    parser.add_argument(
        "--version", action="version", version=f"MiniSearch {__version__}"
    )
    return parser.parse_args(argv)


MIN_WINDOW_WIDTH = 900
MIN_WINDOW_HEIGHT = 600
MAX_WINDOW_SIZE = 5000
# On macOS the title bar sits above the web content the window size describes.
WINDOW_FRAME_MARGIN = 28


def fit_window_size(
    width: int, height: int, bounds: tuple[int, int] | None = None
) -> tuple[int, int]:
    """Keep the window on the display and above the usable minimum.

    ``bounds`` is the visible frame of the main screen as (width, height). A
    saved 1440x900 window on a 1280x800 display would otherwise open partly
    off-screen, putting the bottom of the interface out of reach.
    """
    try:
        width = int(width)
        height = int(height)
    except (TypeError, ValueError):
        width, height = MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT
    width = min(max(width, MIN_WINDOW_WIDTH), MAX_WINDOW_SIZE)
    height = min(max(height, MIN_WINDOW_HEIGHT), MAX_WINDOW_SIZE)

    if bounds is not None:
        max_width, max_height = bounds
        if max_width > 0:
            width = min(width, max_width)
        if max_height > WINDOW_FRAME_MARGIN:
            height = min(height, max_height - WINDOW_FRAME_MARGIN)
    return width, height


def _macos_visible_bounds() -> tuple[int, int] | None:
    """The main screen's usable size, or ``None`` on other platforms.

    Deliberately not ``webview.screens``: that call initialises a GUI backend
    before ``webview.start(gui=...)`` gets to pick one, which on Linux can set
    up GTK in front of the Qt backend this app prefers.
    """
    if sys.platform != "darwin":
        return None
    try:
        import AppKit

        screen = AppKit.NSScreen.mainScreen()
        frame = screen.visibleFrame() if screen is not None else None
        if frame is None:
            return None
        return (int(frame.size.width), int(frame.size.height))
    except Exception:  # pragma: no cover - macOS-only, AppKit is always present
        return None


def _preferred_gui() -> str | None:
    override = os.environ.get("MINI_SEARCH_WEBVIEW_GUI")
    if override:
        return override
    if sys.platform.startswith("linux") and importlib.util.find_spec("PySide6"):
        return "qt"
    return None


def _message_window(title: str, message: str) -> None:
    """Show a small native window for startup/instance errors."""
    try:
        import webview
    except Exception:
        print(f"{title}\n\n{message}", file=sys.stderr)
        return

    body = html.escape(message).replace("\n", "<br>")
    document = (
        "<!doctype html><meta charset='utf-8'>"
        "<style>"
        "body{margin:0;background:#f4f1e9;color:#1b1a16;font:15px/1.55 system-ui,sans-serif;}"
        "main{max-width:540px;margin:0 auto;padding:34px 28px;}"
        "h1{font:500 28px/1.1 Georgia,serif;letter-spacing:-.02em;margin:0 0 14px;}"
        "p{color:#4b473d;margin:0;}"
        "code{font:12px ui-monospace,monospace;background:#e7e2d6;padding:2px 4px;}"
        "</style>"
        f"<main><h1>{html.escape(title)}</h1><p>{body}</p></main>"
    )
    webview.create_window(title, html=document, width=580, height=360, background_color="#f4f1e9")
    webview.start()


def _show_already_running(paths: DesktopPaths) -> int:
    _message_window(
        "MiniSearch is already running",
        "Close the existing MiniSearch window before opening another one.\n\n"
        f"Data directory: {paths.data_dir}",
    )
    return 2


def run_desktop(args: argparse.Namespace, paths: DesktopPaths) -> int:
    logger = configure_logging(paths.log_path, debug=args.debug)
    logger.info("Starting MiniSearch desktop")
    token = secrets.token_urlsafe(32)
    engine: Any = None
    handle: ServerHandle | None = None

    try:
        engine, app = build_runtime(paths, token)
        handle = start_server(app)
        logger.info("Search server ready on loopback port %s", handle.port)

        try:
            import webview
        except Exception as exc:
            raise RuntimeError(
                "The native window backend is unavailable. Install the desktop "
                "dependencies (pywebview, plus PySide6 on Linux) and try again."
            ) from exc

        store = SettingsStore(paths.settings_path)
        settings = store.load()
        window_width, window_height = fit_window_size(
            settings.window_width, settings.window_height, _macos_visible_bounds()
        )
        bridge = DesktopBridge(
            engine=engine,
            settings_store=store,
            sample_source=demo_notes_dir(),
            data_dir=paths.data_dir,
            log_path=paths.log_path,
            app_version=__version__,
        )
        # Create the About window before the event loop. A native menu callback
        # can then simply show it; create_window() after start() is not reliably
        # processed on the main thread.
        bridge.about_window = webview.create_window(
            "About MiniSearch",
            html=bridge.about_html(),
            width=480,
            height=430,
            hidden=True,
            background_color="#fbfaf5",
            text_select=True,
        )
        window = webview.create_window(
            "MiniSearch",
            url=f"{handle.base_url}/?token={token}",
            js_api=bridge,
            width=window_width,
            height=window_height,
            min_size=(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT),
            background_color="#f4f1e9",
            text_select=True,
        )
        bridge.window = window

        def persist_window_size() -> None:
            try:
                width = int(getattr(window, "width", settings.window_width))
                height = int(getattr(window, "height", settings.window_height))
                if (
                    MIN_WINDOW_WIDTH <= width <= MAX_WINDOW_SIZE
                    and MIN_WINDOW_HEIGHT <= height <= MAX_WINDOW_SIZE
                ):
                    settings.window_width = width
                    settings.window_height = height
                    store.save(settings)
            except (OSError, TypeError, ValueError):
                logger.exception("Could not persist window size")

        try:
            window.events.closed += persist_window_size
        except (AttributeError, TypeError):  # pragma: no cover - older pywebview
            pass

        gui = _preferred_gui()
        menus = build_menu(window, bridge)
        logger.info("Opening native window with backend %s", gui or "auto")
        webview.start(
            debug=args.debug,
            gui=gui,
            private_mode=False,
            storage_path=str(paths.webview_storage_dir),
            menu=menus,
        )
        return 0
    except Exception as exc:
        logger.exception("Desktop startup failed")
        _message_window(
            "MiniSearch could not start",
            f"{exc}\n\nLog file: {paths.log_path}",
        )
        return 1
    finally:
        if engine is not None:
            try:
                engine.stop_watching()
            except Exception:  # pragma: no cover - best-effort cleanup
                logger.exception("Could not stop folder watcher")
        if handle is not None:
            handle.stop()
            logger.info("Search server stopped")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.self_test:
        return run_self_test()

    paths = resolve_paths(args.data_dir)
    try:
        ensure_app_dirs(paths)
    except OSError as exc:
        print(f"MiniSearch could not create its data directory: {exc}", file=sys.stderr)
        return 1

    lock = InstanceLock(paths.lock_path)
    if not lock.acquire():
        return _show_already_running(paths)
    try:
        return run_desktop(args, paths)
    finally:
        lock.release()


if __name__ == "__main__":  # pragma: no cover - module entry
    raise SystemExit(main())
