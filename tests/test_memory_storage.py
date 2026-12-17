from __future__ import annotations

from pathlib import Path

from search_engine.engine import MiniSearchEngine


def test_memory_database_indexes_searches_and_resets(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "alpha.txt").write_text("memory search engine notes", encoding="utf-8")
    (folder / "beta.txt").write_text("python local ranking", encoding="utf-8")
    engine = MiniSearchEngine(":memory:")
    try:
        stats = engine.index_folder(str(folder))
        assert stats.indexed_count == 2

        response = engine.search("memory")
        assert response.total_hits == 1
        hit = response.hits[0]
        assert hit.filename == "alpha.txt"
        document = engine.get_document(hit.doc_id)
        assert document is not None
        assert "memory" in document.content

        again = engine.index_folder(str(folder))
        assert again.unchanged_count == 2
        assert again.indexed_count == 0

        assert engine.delete_database() == 0
        assert engine.get_stats() is None
        assert engine.search("memory").total_hits == 0

        rebuilt = engine.index_folder(str(folder))
        assert rebuilt.indexed_count == 2
        assert engine.search("memory").total_hits == 1
    finally:
        engine.close()


def test_memory_engines_do_not_share_data(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "note.txt").write_text("private search note", encoding="utf-8")
    first = MiniSearchEngine(":memory:")
    second = MiniSearchEngine(":memory:")
    try:
        first.index_folder(str(folder))
        assert first.get_stats() is not None
        assert second.get_stats() is None
    finally:
        first.close()
        second.close()
