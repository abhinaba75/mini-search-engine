from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from search_engine.contracts import SearchServiceProtocol
from search_engine.engine import MiniSearchEngine

ADVERSARIAL_QUERIES = [
    "",
    "   ",
    "c++",
    "foo-bar",
    'NEAR("x"',
    "AND OR NOT",
    "title:hack",
    "a*b:c",
    '"unclosed quote',
    '""',
    "-draft",
    '"-"',
    "+++",
]


def test_implements_the_service_protocol(indexed_engine: MiniSearchEngine) -> None:
    assert isinstance(indexed_engine, SearchServiceProtocol)


def test_word_search_ranks_and_explains(indexed_engine: MiniSearchEngine) -> None:
    response = indexed_engine.search("search engine")
    assert response.total_hits >= 3
    assert response.hits
    top = response.hits[0]
    assert top.score > 0
    assert top.normalized_pct == 100.0
    assert top.snippets
    assert top.score_breakdown.terms
    assert all(term.df > 0 for term in top.score_breakdown.terms)
    assert top.score_breakdown.avg_doc_length > 0
    assert response.duration_ms >= 0


def test_exact_phrase_only_returns_positional_matches(tmp_path: Path) -> None:
    folder = tmp_path / "phrase"
    folder.mkdir()
    (folder / "together.txt").write_text(
        "The search engine ranks results. A search engine is useful.", encoding="utf-8"
    )
    (folder / "apart.txt").write_text(
        "Search is useful. Every engine differs.", encoding="utf-8"
    )
    engine = MiniSearchEngine(tmp_path / "phrase.db")
    engine.index_folder(str(folder))

    phrase = engine.search('"search engine"')
    assert [hit.filename for hit in phrase.hits] == ["together.txt"]

    words = engine.search("search engine")
    assert {hit.filename for hit in words.hits} == {"together.txt", "apart.txt"}
    engine.close()


def test_exclusions_filter_content_and_filename(tmp_path: Path) -> None:
    folder = tmp_path / "exclusions"
    folder.mkdir()
    (folder / "draft.txt").write_text("ranking notes for a draft", encoding="utf-8")
    (folder / "final.txt").write_text("ranking notes ready to publish", encoding="utf-8")
    (folder / "other.txt").write_text("unrelated cooking notes", encoding="utf-8")
    engine = MiniSearchEngine(tmp_path / "exclusions.db")
    engine.index_folder(str(folder))

    response = engine.search("ranking -draft")
    assert [hit.filename for hit in response.hits] == ["final.txt"]
    assert response.excluded_terms == ["draft"]
    engine.close()


def test_phrase_queries_are_filtered_and_boosted(indexed_engine: MiniSearchEngine) -> None:
    response = indexed_engine.search('"search engine"')
    assert response.parsed_phrases == ["search engine"]
    assert response.parsed_terms == []
    for hit in response.hits:
        assert hit.score_breakdown.phrase_boost > 0
        assert any("search engine" in snippet.casefold() for snippet in hit.snippets) or hit.snippets


def test_blank_query_is_safe(indexed_engine: MiniSearchEngine) -> None:
    response = indexed_engine.search("   ")
    assert response.total_hits == 0
    assert response.hits == []
    assert response.warning


def test_exclusions_only_query_is_explained(indexed_engine: MiniSearchEngine) -> None:
    response = indexed_engine.search("-draft")
    assert response.total_hits == 0
    assert response.warning is not None
    assert "only excluded" in response.warning


def test_exclusions_only_typo_gets_a_suggestion(
    indexed_engine: MiniSearchEngine,
) -> None:
    response = indexed_engine.search("-serch")
    assert response.total_hits == 0
    assert response.warning is not None
    assert response.did_you_mean == "-search"


@pytest.mark.parametrize("query", ADVERSARIAL_QUERIES)
def test_hostile_queries_never_crash(
    indexed_engine: MiniSearchEngine, query: str
) -> None:
    response = indexed_engine.search(query)
    assert response.total_hits >= 0
    assert response.query == query


def test_typo_recovery(indexed_engine: MiniSearchEngine) -> None:
    response = indexed_engine.search("serch")
    assert response.total_hits == 0
    assert response.did_you_mean == "search"


def test_pagination_and_normalized_percentages(indexed_engine: MiniSearchEngine) -> None:
    first = indexed_engine.search("search", limit=1, offset=0)
    second = indexed_engine.search("search", limit=1, offset=1)
    assert first.total_hits == second.total_hits
    assert first.hits[0].doc_id != second.hits[0].doc_id
    assert first.hits[0].normalized_pct == 100.0
    assert 0 < second.hits[0].normalized_pct <= 100.0


def test_single_file_corpus_has_positive_score(tmp_path: Path) -> None:
    folder = tmp_path / "single"
    folder.mkdir()
    (folder / "only.txt").write_text(
        "python python python and a few other words in a note", encoding="utf-8"
    )
    engine = MiniSearchEngine(tmp_path / "single.db")
    engine.index_folder(str(folder))
    response = engine.search("python")
    assert response.total_hits == 1
    assert response.hits[0].score > 0
    assert response.hits[0].normalized_pct == 100.0
    engine.close()


def test_document_lookup(indexed_engine: MiniSearchEngine) -> None:
    hit = indexed_engine.search("ranking").hits[0]
    document = indexed_engine.get_document(hit.doc_id)
    assert document is not None
    assert document.filename == hit.filename
    assert document.content
    assert indexed_engine.get_document(999999) is None


def test_stats_and_no_index(tmp_path: Path) -> None:
    engine = MiniSearchEngine(tmp_path / "empty.db")
    assert engine.get_stats() is None
    response = engine.search("search")
    assert response.total_hits == 0
    assert response.warning is not None
    engine.close()


def test_incremental_indexing_and_pruning(
    indexed_engine: MiniSearchEngine, notes_folder: Path
) -> None:
    baseline = indexed_engine.get_stats()
    assert baseline is not None
    total = baseline.indexed_count

    again = indexed_engine.index_folder(str(notes_folder))
    assert again.indexed_count == 0
    assert again.unchanged_count == total
    assert again.removed_count == 0

    alpha = notes_folder / "alpha.txt"
    alpha.write_text(alpha.read_text(encoding="utf-8") + "\nzebra quokka", encoding="utf-8")
    changed = indexed_engine.index_folder(str(notes_folder))
    assert changed.indexed_count == 1
    assert changed.unchanged_count == total - 1

    (notes_folder / "beta.md").unlink()
    removed = indexed_engine.index_folder(str(notes_folder))
    assert removed.removed_count == 1
    assert all(hit.filename != "beta.md" for hit in indexed_engine.search("ranking").hits)


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read chmod-000 files")
def test_newly_unreadable_file_loses_its_stale_index(
    indexed_engine: MiniSearchEngine, notes_folder: Path
) -> None:
    assert indexed_engine.search("gardening").total_hits >= 1
    gamma = notes_folder / "gamma.txt"
    gamma.chmod(0)
    try:
        stats = indexed_engine.index_folder(str(notes_folder))
        assert stats.removed_count >= 1
        assert all(
            skipped.filename != "gamma.txt" or skipped.reason == "permission_denied"
            for skipped in stats.skipped_files
        )
        assert indexed_engine.search("gardening").total_hits == 0
    finally:
        gamma.chmod(0o644)


def test_watcher_indexes_a_new_note(
    indexed_engine: MiniSearchEngine, notes_folder: Path
) -> None:
    if not indexed_engine.start_watching():
        pytest.skip("watchdog is unavailable in this environment")
    try:
        (notes_folder / "live.txt").write_text(
            "A unique quokka note about live search.", encoding="utf-8"
        )
        deadline = time.time() + 8.0
        response = indexed_engine.search("quokka")
        while response.total_hits == 0 and time.time() < deadline:
            time.sleep(0.25)
            response = indexed_engine.search("quokka")
        assert response.total_hits == 1
        assert indexed_engine.get_stats().watcher_active is True
    finally:
        indexed_engine.stop_watching()
    assert indexed_engine.get_stats().watcher_active is False


def test_delete_database_removes_files_and_allows_reindexing(
    tmp_path: Path, notes_folder: Path
) -> None:
    db_path = tmp_path / "delete.db"
    engine = MiniSearchEngine(db_path)
    try:
        stats = engine.index_folder(str(notes_folder))
        assert stats.indexed_count == 4
        assert db_path.is_file()

        freed = engine.delete_database()
        assert freed > 0
        assert not db_path.exists()
        assert not Path(f"{db_path}-wal").exists()
        assert not Path(f"{db_path}-shm").exists()

        # Reading stats/search must not recreate an empty database file.
        assert engine.get_stats() is None
        assert engine.search("search").total_hits == 0
        assert not db_path.exists()

        # Re-indexing recreates the database cleanly.
        reindexed = engine.index_folder(str(notes_folder))
        assert reindexed.indexed_count == 4
        assert db_path.is_file()
        assert engine.search("search engine").total_hits >= 3
    finally:
        engine.close()


def test_offset_past_the_last_hit_returns_an_empty_page(
    indexed_engine: MiniSearchEngine,
) -> None:
    total = indexed_engine.search("search").total_hits
    assert total >= 1

    response = indexed_engine.search("search", limit=5, offset=total + 50)
    assert response.total_hits == total
    assert response.hits == []


def test_limit_is_clamped_between_one_and_one_hundred(
    indexed_engine: MiniSearchEngine,
) -> None:
    total = indexed_engine.search("search").total_hits
    assert total >= 1

    assert len(indexed_engine.search("search", limit=0).hits) == 1
    assert len(indexed_engine.search("search", limit=-4).hits) == 1
    assert len(indexed_engine.search("search", limit=10_000).hits) == min(total, 100)


def test_search_falls_back_when_limit_or_offset_is_not_a_number(
    indexed_engine: MiniSearchEngine,
) -> None:
    baseline = indexed_engine.search("search", limit=20, offset=0)
    response = indexed_engine.search("search", limit="bad", offset="bad")  # type: ignore[arg-type]
    assert response.total_hits == baseline.total_hits
    assert len(response.hits) == len(baseline.hits)


def test_get_document_rejects_non_integer_ids(
    indexed_engine: MiniSearchEngine,
) -> None:
    assert indexed_engine.get_document("bad") is None  # type: ignore[arg-type]
    assert indexed_engine.get_document(None) is None  # type: ignore[arg-type]


def test_full_rebuild_drops_deleted_files(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "alpha.txt").write_text("alpha ranking notes", encoding="utf-8")
    (folder / "beta.txt").write_text("beta quokka notes", encoding="utf-8")
    engine = MiniSearchEngine(tmp_path / "full.db")
    try:
        assert engine.index_folder(str(folder)).indexed_count == 2
        (folder / "beta.txt").unlink()
        rebuilt = engine.index_folder(str(folder), incremental=False)
        assert rebuilt.indexed_count == 1
        assert rebuilt.unchanged_count == 0
        assert engine.search("quokka").total_hits == 0
        assert engine.search("ranking").total_hits == 1
    finally:
        engine.close()


def test_index_folder_reports_missing_and_non_directory_paths(tmp_path: Path) -> None:
    engine = MiniSearchEngine(tmp_path / "errors.db")
    try:
        with pytest.raises(FileNotFoundError):
            engine.index_folder(str(tmp_path / "missing"))
        file_path = tmp_path / "note.txt"
        file_path.write_text("search", encoding="utf-8")
        with pytest.raises(NotADirectoryError):
            engine.index_folder(str(file_path))
    finally:
        engine.close()
