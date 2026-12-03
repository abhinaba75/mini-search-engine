from __future__ import annotations

from pathlib import Path

from search_engine.engine import MiniSearchEngine


def test_packaged_starter_corpus_indexes_without_posix_permissions(tmp_path: Path) -> None:
    source = Path(__file__).resolve().parents[1] / "assets" / "sample_notes"
    assert source.is_dir(), "the packaged starter corpus is missing"

    engine = MiniSearchEngine(tmp_path / "sample.db")
    try:
        stats = engine.index_folder(str(source))
        assert stats.indexed_count >= 5
        assert stats.skipped_count >= 1
        reasons = {skipped.reason for skipped in stats.skipped_files}
        assert "empty_file" in reasons
        assert "binary_file" in reasons

        hits = engine.search("ranking")
        assert hits.total_hits >= 1
        assert any(hit.filename == "ranking-notes.md" for hit in hits.hits)
    finally:
        engine.close()
