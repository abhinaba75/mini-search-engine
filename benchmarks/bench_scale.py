#!/usr/bin/env python3
"""Measure indexing throughput and search latency on synthetic note folders.

Usage:
    python benchmarks/bench_scale.py
    python benchmarks/bench_scale.py --sizes 500,2000 --queries 60

The benchmark builds a fresh index for every size, then runs a mixed query set
several times and reports P50/P95 search latency. It uses a temporary directory
and removes it afterwards, so it never touches the demo or project index.
"""

from __future__ import annotations

import argparse
import math
import random
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from search_engine.engine import MiniSearchEngine  # noqa: E402

TOPIC_WORDS = [
    "search",
    "engine",
    "index",
    "bm25",
    "sqlite",
    "fts5",
    "tokenizer",
    "phrase",
    "ranking",
    "algorithm",
    "snippet",
    "watcher",
    "folder",
    "query",
    "stemming",
    "relevance",
]

FILLER_WORDS = (
    "the of and to in a is for on with as by at from this that it be or an we they "
    "note notes wrote read think about over under after before while local quick slow "
    "file files text data list table build test small large first second next last"
).split()

QUERIES = [
    "search engine",
    '"search engine"',
    "bm25 ranking",
    "sqlite index",
    "tokenizer stemming",
    "phrase query",
    "algorithm",
    "watcher folder",
    "c++",
    "-draft notes",
]


def make_note(rng: random.Random, number: int) -> str:
    words: list[str] = [f"Note {number}", ""]
    target = rng.randint(70, 190)
    while len(words) < target:
        if rng.random() < 0.55:
            words.append(
                f"The {rng.choice(TOPIC_WORDS)} was reviewed with "
                f"{rng.randint(2, 9)} observations about {rng.choice(TOPIC_WORDS)}."
            )
        else:
            sentence = " ".join(rng.choice(FILLER_WORDS) for _ in range(rng.randint(7, 14)))
            words.append(sentence.capitalize() + ".")
    return "# " + "\n\n".join(words) + "\n"


def generate_folder(root: Path, size: int, rng: random.Random) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for number in range(size):
        (root / f"note_{number:05d}.txt").write_text(
            make_note(rng, number), encoding="utf-8"
        )


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * pct / 100.0
    lower = math.floor(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def run_size(size: int, queries: int, seed: int) -> dict[str, float]:
    rng = random.Random(seed + size)
    with tempfile.TemporaryDirectory(prefix=f"mini-search-bench-{size}-") as tmp:
        base = Path(tmp)
        notes = base / "notes"
        db_path = base / "index.db"
        generate_folder(notes, size, rng)

        engine = MiniSearchEngine(str(db_path))

        started = time.perf_counter()
        stats = engine.index_folder(str(notes), incremental=False)
        index_seconds = time.perf_counter() - started

        # Warm the caches before measuring.
        for query in QUERIES[:3]:
            engine.search(query, limit=10)

        durations: list[float] = []
        hit_counts: list[int] = []
        for i in range(queries):
            query = QUERIES[i % len(QUERIES)]
            started = time.perf_counter()
            response = engine.search(query, limit=10)
            durations.append((time.perf_counter() - started) * 1000.0)
            hit_counts.append(response.total_hits)

        engine.stop_watching()
        db_bytes = db_path.stat().st_size if db_path.exists() else 0

    return {
        "files": float(stats.indexed_count),
        "index_seconds": index_seconds,
        "files_per_second": stats.indexed_count / index_seconds if index_seconds else 0.0,
        "p50_ms": percentile(durations, 50),
        "p95_ms": percentile(durations, 95),
        "avg_hits": sum(hit_counts) / len(hit_counts) if hit_counts else 0.0,
        "db_mb": db_bytes / (1024 * 1024),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bench_scale.py",
        description="Index synthetic folders and measure search P50/P95 latency.",
    )
    parser.add_argument(
        "--sizes",
        default="500,2000",
        help="comma-separated folder sizes (default: 500,2000)",
    )
    parser.add_argument(
        "--queries",
        type=int,
        default=40,
        help="search repetitions per folder size (default: 40)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=7,
        help="random seed for deterministic notes (default: 7)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        sizes = [int(part) for part in args.sizes.split(",") if part.strip()]
    except ValueError:
        print("error: --sizes must be a comma-separated list of integers", file=sys.stderr)
        return 2
    if not sizes or any(size <= 0 for size in sizes):
        print("error: every size must be a positive integer", file=sys.stderr)
        return 2
    if args.queries <= 0:
        print("error: --queries must be positive", file=sys.stderr)
        return 2

    print(f"Python {sys.version.split()[0]} · SQLite {sqlite3.sqlite_version}")
    print(f"Queries per size: {args.queries} · seed: {args.seed}")
    print()
    header = (
        f"{'files':>6}  {'index s':>8}  {'files/s':>9}  "
        f"{'P50 ms':>7}  {'P95 ms':>7}  {'avg hits':>8}  {'db MB':>6}"
    )
    print(header)
    print("-" * len(header))

    for size in sizes:
        print(f"indexing {size} notes ...", file=sys.stderr, flush=True)
        try:
            result = run_size(size, args.queries, args.seed)
        except Exception as exc:  # noqa: BLE001 - benchmark should report, not traceback
            print(f"error: size {size} failed: {exc}", file=sys.stderr)
            return 1
        print(
            f"{int(result['files']):>6}  {result['index_seconds']:>8.2f}  "
            f"{result['files_per_second']:>9.1f}  {result['p50_ms']:>7.2f}  "
            f"{result['p95_ms']:>7.2f}  {result['avg_hits']:>8.1f}  "
            f"{result['db_mb']:>6.2f}"
        )

    print()
    print("P50/P95 are wall-clock times for engine.search() over a mixed query set,")
    print("including query parsing, FTS5 candidate retrieval and BM25 rescoring.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
