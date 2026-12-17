"""Command line interface for the Mini Search Engine.

Four commands share the same engine as the web application:

    mini-search index  <folder> [--db PATH] [--full]
    mini-search search "<query>" [--limit N] [--db PATH]
    mini-search serve  [folder] [--host H] [--port P] [--db PATH] [--watch]
    mini-search stats  [--db PATH]

Core modules are imported lazily inside the handlers so ``--help`` works even
before the engine is installed.
"""

from __future__ import annotations

import argparse
import html
import os
import sys
from pathlib import Path
from collections.abc import Sequence

from . import __version__
from .contracts import IndexStats, SearchResponse

DEFAULT_DB = os.environ.get("MINI_SEARCH_DB", ".index/mini_search.db")

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"

_MARK_OPEN = "\x00"
_MARK_CLOSE = "\x01"


def _detect_color() -> bool:
    if os.environ.get("NO_COLOR") is not None:
        return False
    if os.environ.get("TERM") == "dumb":
        return False
    try:
        return sys.stdout.isatty()
    except (AttributeError, ValueError):  # pragma: no cover - unusual streams
        return False


_COLOR = _detect_color()


def _style(text: str, *codes: str) -> str:
    if not _COLOR or not codes:
        return text
    return "".join(codes) + text + RESET


def _fmt_ms(milliseconds: float) -> str:
    if milliseconds < 1:
        return f"{milliseconds:.2f} ms"
    if milliseconds < 1000:
        return f"{milliseconds:.1f} ms"
    return f"{milliseconds / 1000:.2f} s"


def _render_snippet(snippet: str) -> str:
    """Turn the API's escaped ``<mark>`` snippet into safe terminal text."""
    text = snippet.replace("<mark>", _MARK_OPEN).replace("</mark>", _MARK_CLOSE)
    text = html.unescape(text)
    if _COLOR:
        text = text.replace(_MARK_OPEN, BOLD + YELLOW).replace(_MARK_CLOSE, RESET)
    else:
        text = text.replace(_MARK_OPEN, "[").replace(_MARK_CLOSE, "]")
    return " ".join(text.split())


def _print_index_stats(stats: IndexStats) -> None:
    print(_style(f"Indexed {stats.folder_path}", BOLD, GREEN))
    print(
        "  scanned {scanned} · indexed {indexed} · unchanged {unchanged} · "
        "removed {removed} · skipped {skipped} · tokens {tokens} · {duration}".format(
            scanned=stats.total_scanned,
            indexed=stats.indexed_count,
            unchanged=stats.unchanged_count,
            removed=stats.removed_count,
            skipped=stats.skipped_count,
            tokens=stats.total_tokens,
            duration=_fmt_ms(stats.duration_ms),
        )
    )
    if not stats.skipped_files:
        return
    print()
    print(_style(f"Skipped files ({stats.skipped_count})", BOLD))
    for skipped in sorted(stats.skipped_files, key=lambda item: (item.reason, item.path)):
        print(
            f"  {_style(skipped.reason.ljust(18), YELLOW)}"
            f"{skipped.filename}  {_style('— ' + skipped.detail, DIM)}"
        )


def _print_search_response(response: SearchResponse) -> None:
    display_query = response.query if response.query.strip() else "(blank)"
    print(_style(f"Search: {display_query}", BOLD, CYAN))

    parsed: list[str] = []
    if response.parsed_terms:
        parsed.append("terms: " + ", ".join(response.parsed_terms))
    if response.parsed_phrases:
        parsed.append("phrases: " + ", ".join(response.parsed_phrases))
    if response.excluded_terms:
        parsed.append("excluded: " + ", ".join(response.excluded_terms))
    if parsed:
        print(_style("  " + " · ".join(parsed), DIM))

    if response.warning:
        print(_style(f"  {response.warning}", YELLOW))
    if response.did_you_mean:
        print(_style(f"  Did you mean: {response.did_you_mean}?", YELLOW))

    print(
        f"  {response.total_hits} hit{'s' if response.total_hits != 1 else ''}"
        f" in {_fmt_ms(response.duration_ms)}"
    )

    if not response.hits:
        if not response.warning and not response.did_you_mean:
            print(_style("  No notes matched. Try fewer words, a different spelling,", DIM))
            print(_style("  or a quoted phrase such as \"search engine\".", DIM))
        return

    for rank, hit in enumerate(response.hits, start=1):
        print()
        print(
            f"{rank:>2}. {_style(hit.filename, BOLD)}  "
            f"{_style(f'{hit.normalized_pct:5.1f}%', GREEN)}  "
            f"{_style(f'BM25 {hit.score:.3f}', DIM)}  "
            f"{hit.match_count} match{'es' if hit.match_count != 1 else ''}"
        )
        print(f"    {_style(hit.relative_path, DIM)}")
        for snippet in hit.snippets:
            print(f"    {_render_snippet(snippet)}")


def _engine(db_path: str):
    from .engine import MiniSearchEngine  # local import: --help works without core

    return MiniSearchEngine(db_path)


def _fail(message: str) -> int:
    print(_style(f"error: {message}", RED), file=sys.stderr)
    return 1


def cmd_index(args: argparse.Namespace) -> int:
    folder = Path(args.folder).expanduser()
    if not folder.is_dir():
        return _fail(f"folder not found or not a directory: {folder}")

    try:
        engine = _engine(args.db)
    except Exception as exc:  # noqa: BLE001 - the CLI must never dump a traceback
        return _fail(f"could not open the index at {args.db}: {exc}")
    try:
        stats = engine.index_folder(str(folder.resolve()), incremental=not args.full)
    except OSError as exc:
        return _fail(f"could not index {folder}: {exc}")
    except Exception as exc:  # noqa: BLE001 - the CLI must never dump a traceback
        return _fail(f"indexing failed: {exc}")

    _print_index_stats(stats)
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    try:
        engine = _engine(args.db)
        stats = engine.get_stats()
    except Exception as exc:  # noqa: BLE001
        return _fail(f"could not read the index at {args.db}: {exc}")

    if stats is None:
        print(_style(f"No index yet at {args.db}", YELLOW))
        print("Run: mini-search index <folder>")
        return 1

    limit = max(1, min(100, args.limit))
    try:
        response = engine.search(args.query, limit=limit)
    except Exception as exc:  # noqa: BLE001
        return _fail(f"search failed: {exc}")

    _print_search_response(response)
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    try:
        engine = _engine(args.db)
        stats = engine.get_stats()
    except Exception as exc:  # noqa: BLE001
        return _fail(f"could not read the index at {args.db}: {exc}")

    if stats is None:
        print(_style(f"No index yet at {args.db}", YELLOW))
        print("Run: mini-search index <folder>")
        return 1

    _print_index_stats(stats)
    watcher = "on" if stats.watcher_active else "off"
    print(f"  watcher: {watcher} · last scan: {_fmt_ms(stats.duration_ms)}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    try:
        import uvicorn
    except ImportError:  # pragma: no cover - dependency is declared in pyproject
        return _fail("uvicorn is not installed; run pip install -e '.[dev]'")

    from .api import create_app

    try:
        engine = _engine(args.db)
    except Exception as exc:  # noqa: BLE001 - the CLI must never dump a traceback
        return _fail(f"could not open the index at {args.db}: {exc}")

    if args.folder:
        folder = Path(args.folder).expanduser()
        if not folder.is_dir():
            return _fail(f"folder not found or not a directory: {folder}")
        try:
            stats = engine.index_folder(str(folder.resolve()), incremental=not args.full)
        except Exception as exc:  # noqa: BLE001
            return _fail(f"indexing failed: {exc}")
        _print_index_stats(stats)

    if args.watch:
        try:
            started = engine.start_watching()
        except Exception as exc:  # noqa: BLE001
            print(_style(f"warning: watcher did not start: {exc}", YELLOW), file=sys.stderr)
            started = False
        if started:
            print(_style("Watcher: on (debounced incremental re-indexing)", GREEN))
        else:
            print(
                _style(
                    "Watcher: unavailable — index a folder first and install watchdog",
                    YELLOW,
                ),
                file=sys.stderr,
            )

    app = create_app(engine)
    display_host = "127.0.0.1" if args.host in {"0.0.0.0", "::"} else args.host
    print(_style(f"Serving the UI on http://{display_host}:{args.port}", BOLD, CYAN))
    print(_style("Press Ctrl+C to stop.", DIM))
    try:
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    except KeyboardInterrupt:  # pragma: no cover - interactive
        pass
    finally:
        engine.stop_watching()
    return 0


def _port(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid port: {value!r}") from exc
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mini-search",
        description=(
            "Local mini search engine: index a folder of text notes, search words "
            "and exact phrases, and serve a zero-build web UI."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  mini-search index ./demo_notes\n"
            "  mini-search search '\"search engine\"' --limit 5\n"
            "  mini-search search 'ranking -draft'\n"
            "  mini-search stats\n"
            "  mini-search serve ./demo_notes --watch\n"
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="command")

    index_parser = subparsers.add_parser(
        "index", help="scan a folder and build or update the index"
    )
    index_parser.add_argument("folder", help="folder containing text notes")
    index_parser.add_argument(
        "--db", default=DEFAULT_DB, help=f"index database (default: {DEFAULT_DB})"
    )
    index_parser.add_argument(
        "--full", action="store_true", help="rebuild from scratch instead of incrementally"
    )
    index_parser.set_defaults(func=cmd_index)

    search_parser = subparsers.add_parser(
        "search", help="search the index and print ranked results"
    )
    search_parser.add_argument(
        "query", nargs="?", default="", help='words, "exact phrases" or -excluded terms'
    )
    search_parser.add_argument(
        "--limit", type=int, default=10, help="maximum number of hits (default: 10)"
    )
    search_parser.add_argument(
        "--db", default=DEFAULT_DB, help=f"index database (default: {DEFAULT_DB})"
    )
    search_parser.set_defaults(func=cmd_search)

    serve_parser = subparsers.add_parser(
        "serve", help="serve the web UI and REST API with uvicorn"
    )
    serve_parser.add_argument(
        "folder", nargs="?", help="optional folder to index on startup"
    )
    serve_parser.add_argument("--host", default="127.0.0.1", help="bind host (default: 127.0.0.1)")
    serve_parser.add_argument("--port", type=_port, default=8000, help="bind port (default: 8000)")
    serve_parser.add_argument(
        "--db", default=DEFAULT_DB, help=f"index database (default: {DEFAULT_DB})"
    )
    serve_parser.add_argument(
        "--watch", action="store_true", help="watch the folder and re-index changes"
    )
    serve_parser.add_argument(
        "--full", action="store_true", help="rebuild on startup instead of incrementally"
    )
    serve_parser.set_defaults(func=cmd_serve)

    stats_parser = subparsers.add_parser("stats", help="print the current index summary")
    stats_parser.add_argument(
        "--db", default=DEFAULT_DB, help=f"index database (default: {DEFAULT_DB})"
    )
    stats_parser.set_defaults(func=cmd_stats)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except KeyboardInterrupt:  # pragma: no cover - interactive
        print(_style("\nInterrupted.", DIM), file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
