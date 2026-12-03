from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from search_engine.engine import MiniSearchEngine  # noqa: E402


@pytest.fixture()
def notes_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "alpha.txt").write_text(
        "Search engine design notes. The search engine ranks results with BM25.\n"
        "An inverted index maps terms to documents. Search relevance matters.\n",
        encoding="utf-8",
    )
    (folder / "beta.md").write_text(
        "# Ranking\nBM25 balances term frequency and document length. "
        "The ranking function rewards rare terms.\n",
        encoding="utf-8",
    )
    (folder / "gamma.txt").write_text(
        "A long note about cooking, gardening and travel. It mentions the search "
        "engine exactly once among many unrelated words. "
        + "filler text about soil and recipes. " * 40,
        encoding="utf-8",
    )
    nested = folder / "nested" / "deeper"
    nested.mkdir(parents=True)
    (nested / "delta.txt").write_text(
        "Nested search note with an inverted index and exact phrase search.\n",
        encoding="utf-8",
    )
    return folder


@pytest.fixture()
def engine(tmp_path: Path) -> MiniSearchEngine:
    instance = MiniSearchEngine(tmp_path / "index.db")
    yield instance
    instance.close()


@pytest.fixture()
def indexed_engine(engine: MiniSearchEngine, notes_folder: Path) -> MiniSearchEngine:
    engine.index_folder(str(notes_folder))
    return engine
