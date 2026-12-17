from __future__ import annotations

from pathlib import Path

import search_engine.storage as storage_module
from search_engine.engine import MiniSearchEngine


def test_postings_chunks_term_and_document_filters(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "alpha.txt").write_text("alpha beta gamma delta", encoding="utf-8")
    (folder / "beta.txt").write_text("alpha beta", encoding="utf-8")
    engine = MiniSearchEngine(tmp_path / "index.db")
    try:
        engine.index_folder(str(folder))
        storage = engine._storage
        terms = ["alpha", "beta", "gamma", "delta", "missing1", "missing2"]

        original = storage_module._chunks
        calls: list[int] = []

        def small_chunks(items, size):
            calls.append(min(size, 2))
            yield from original(items, min(size, 2))

        monkeypatch.setattr(storage_module, "_chunks", small_chunks)

        rows = storage.postings(terms)
        assert {term for _doc_id, term, _tf in rows} == {
            "alpha",
            "beta",
            "gamma",
            "delta",
        }
        assert calls, "postings must use _chunks for term filters"

        calls.clear()
        doc_id = rows[0][0]
        rows_for_doc = storage.postings(terms, [doc_id, doc_id])
        assert rows_for_doc
        assert all(row_doc_id == doc_id for row_doc_id, _term, _tf in rows_for_doc)
        assert len(calls) > 1, "postings must chunk both term and document filters"
    finally:
        engine.close()
