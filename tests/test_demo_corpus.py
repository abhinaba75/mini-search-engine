from __future__ import annotations

from pathlib import Path

from scripts.generate_demo_corpus import main as generate_corpus
from search_engine.engine import MiniSearchEngine


def test_demo_corpus_end_to_end(tmp_path: Path) -> None:
    corpus = tmp_path / "demo_notes"
    assert generate_corpus(["--output", str(corpus)]) == 0
    assert corpus.is_dir()

    engine = MiniSearchEngine(tmp_path / "demo.db")
    stats = engine.index_folder(str(corpus))

    assert stats.indexed_count == 31
    assert stats.skipped_count == 5
    assert stats.total_scanned == 36
    assert {skipped.reason for skipped in stats.skipped_files} == {
        "empty_file",
        "binary_file",
        "permission_denied",
        "broken_symlink",
    }

    dense = engine.search('"search engine"')
    assert dense.total_hits >= 2
    assert dense.hits[0].filename == "dense_note.txt"
    assert dense.hits[0].normalized_pct == 100.0
    sparse_files = {hit.filename for hit in dense.hits}
    assert "sparse_note.txt" in sparse_files

    xss = engine.search("script")
    snippets = " ".join(
        snippet for hit in xss.hits for snippet in hit.snippets
    )
    # The tag is escaped; the query term inside it may be wrapped in <mark>,
    # so assert on the escaped delimiters rather than the contiguous string.
    assert "<script>" not in snippets
    assert "&lt;" in snippets and "&gt;" in snippets
    assert "alert('xss')" in snippets

    nested = engine.search("nested")
    assert any("nested" in hit.relative_path for hit in nested.hits)

    accented = engine.search("café")
    assert any(hit.filename == "latin1_cafe.txt" for hit in accented.hits)

    utf16 = engine.search("invoice")
    assert isinstance(utf16.total_hits, int)

    engine.close()


def test_demo_corpus_is_deterministic(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    assert generate_corpus(["--output", str(first)]) == 0
    assert generate_corpus(["--output", str(second)]) == 0

    ignored = {".demo_corpus_manifest.json", "unreadable.txt"}
    first_files = {
        path.relative_to(first).as_posix(): path.read_bytes()
        for path in first.rglob("*")
        if path.is_file() and path.name not in ignored
    }
    second_files = {
        path.relative_to(second).as_posix(): path.read_bytes()
        for path in second.rglob("*")
        if path.is_file() and path.name not in ignored
    }
    assert first_files == second_files
