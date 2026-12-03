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
    parser.add_argument("--version", action="version", version="MiniSearch 1.0.0")
    return parser.parse_args(argv)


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
        bridge = DesktopBridge(
            engine=engine,
            settings_store=store,
            sample_source=demo_notes_dir(),
            data_dir=paths.data_dir,
            log_path=paths.log_path,
            app_version="1.0.0",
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
            width=settings.window_width,
            height=settings.window_height,
            min_size=(900, 600),
            background_color="#f4f1e9",
            text_select=True,
        )
        bridge.window = window

        def persist_window_size() -> None:
            try:
                width = int(getattr(window, "width", settings.window_width))
                height = int(getattr(window, "height", settings.window_height))
                if 600 <= width <= 5000 and 600 <= height <= 5000:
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
