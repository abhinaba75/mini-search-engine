"""MiniSearchEngine: the facade that implements SearchServiceProtocol.

Search pipeline:

    parse (safe) -> candidate ids (FTS5 union postings) -> BM25 rescoring with
    per-term evidence -> phrase/title boosts -> escaped snippets -> response.

SQLite writes for a scan are one transaction and the engine serializes scans
against searches, so the API never sees a half-indexed folder.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .contracts import (
    DocumentContent,
    IndexStats,
    ScoreBreakdown,
    SearchHit,
    SearchResponse,
    TermContribution,
)
from .fuzzy import suggest_query
from .ingestion import DEFAULT_MAX_FILE_BYTES, scan_folder
from .query_parser import ParsedQuery, parse_query
from .ranking import PhraseStats, TermStats, normalize_percentages, score_document
from .snippets import make_snippets
from .storage import Storage
from .textproc import count_sequence, stem, tokenize, tokenize_with_offsets
from .watcher import DEFAULT_DEBOUNCE_SECONDS, FolderWatcher

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class _Ranked:
    doc_id: int
    score: float
    contributions: list[TermContribution] = field(default_factory=list)
    phrase_boost: float = 0.0
    title_boost: float = 0.0
    doc_length: int = 0
    match_count: int = 0


class MiniSearchEngine:
    """Local, explainable full-text search over one folder of text notes."""

    def __init__(
        self,
        db_path: str | Path = ".index/mini_search.db",
        *,
        max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
        debounce_seconds: float = DEFAULT_DEBOUNCE_SECONDS,
    ) -> None:
        self.db_path = str(db_path)
        self.max_file_bytes = max_file_bytes
        self.debounce_seconds = debounce_seconds
        self._storage = Storage(self.db_path)
        self._lock = threading.RLock()
        self._watcher: FolderWatcher | None = None
        self._watching_folder: str | None = None
        self._vocabulary_cache: list[str] | None = None

    # ---------------------------------------------------------------- indexing
    def index_folder(self, folder_path: str, incremental: bool = True) -> IndexStats:
        started = time.perf_counter()
        folder = Path(folder_path).expanduser()
        if not folder.exists():
            raise FileNotFoundError(f"Folder does not exist: {folder}")
        if not folder.is_dir():
            raise NotADirectoryError(f"Not a directory: {folder}")
        resolved = folder.resolve()

        with self._lock:
            restart_watcher = (
                self._watcher is not None
                and self._watcher.active
                and self._watching_folder != str(resolved)
            )
            if restart_watcher:
                self.stop_watching()

            scan = scan_folder(resolved, max_file_bytes=self.max_file_bytes)
            outcome = self._storage.apply_scan(
                resolved,
                scan.documents,
                scan.skipped,
                incremental,
            )
            self._vocabulary_cache = None

            stats = IndexStats(
                folder_path=str(resolved),
                total_scanned=scan.total_scanned,
                indexed_count=outcome.indexed_count,
                skipped_count=len(scan.skipped),
                unchanged_count=outcome.unchanged_count,
                removed_count=outcome.removed_count,
                total_tokens=self._storage.total_tokens(str(resolved)),
                duration_ms=round((time.perf_counter() - started) * 1000.0, 2),
                watcher_active=self.is_watching,
                skipped_files=list(scan.skipped),
            )
            self._storage.set_stats(stats)

            if restart_watcher:
                self.start_watching()
                stats = stats.model_copy(update={"watcher_active": self.is_watching})
                self._storage.set_stats(stats)

            return stats

    # ------------------------------------------------------------------ search
    def search(self, query: str, limit: int = 20, offset: int = 0) -> SearchResponse:
        started = time.perf_counter()
        try:
            safe_limit = max(1, min(int(limit), 100))
        except (TypeError, ValueError):
            safe_limit = 20
        try:
            safe_offset = max(0, int(offset))
        except (TypeError, ValueError):
            safe_offset = 0

        parsed = parse_query(query)
        if parsed.is_empty:
            suggestion = (
                self._suggest(query)
                if parsed.excluded_terms or parsed.excluded_phrases
                else None
            )
            return self._empty_response(
                query, parsed, started, parsed.warning, suggestion
            )

        if self._storage.get_stats() is None:
            return self._empty_response(
                query,
                parsed,
                started,
                "No folder has been indexed yet. Enter a folder path and click "
                "Index folder.",
            )

        with self._lock:
            return self._search_locked(
                query, parsed, safe_limit, safe_offset, started
            )

    def _search_locked(
        self,
        query: str,
        parsed: ParsedQuery,
        limit: int,
        offset: int,
        started: float,
    ) -> SearchResponse:
        words = parsed.scoring_terms()
        if not words:
            return self._empty_response(
                query,
                parsed,
                started,
                "That query contains no searchable letters or digits.",
            )

        phrase_pairs: list[tuple[str, list[str]]] = []
        for phrase in parsed.phrases:
            stems = tokenize(phrase)
            if stems:
                phrase_pairs.append((phrase, stems))

        display_by_stem: dict[str, str] = {}
        for word in words:
            display_by_stem.setdefault(stem(word), word)
        unique_stems = list(display_by_stem)

        candidate_ids: set[int] = set()
        fts_query = parsed.to_fts_query()
        if fts_query:
            candidate_ids.update(self._storage.fts_candidates(fts_query))
        candidate_ids.update(self._storage.doc_ids_for_terms(unique_stems))

        if phrase_pairs:
            phrase_query = parsed.to_phrase_fts_query()
            phrase_ids = (
                set(self._storage.fts_candidates(phrase_query))
                if phrase_query
                else set()
            )
            if not phrase_ids:
                phrase_text = " and ".join(
                    f"\u201c{phrase}\u201d" for phrase, _stems in phrase_pairs
                )
                return self._empty_response(
                    query,
                    parsed,
                    started,
                    f"No note contains the exact phrase {phrase_text}.",
                    self._suggest(query),
                )
            candidate_ids &= phrase_ids

        if not candidate_ids:
            return self._no_hits(query, parsed, started)

        metas = self._storage.document_meta(candidate_ids)
        candidate_ids &= set(metas)
        if not candidate_ids:
            return self._no_hits(query, parsed, started)

        excluded_stems = {stem(word) for word in parsed.excluded_terms}
        excluded_phrase_stems: list[list[str]] = []
        for phrase in parsed.excluded_phrases:
            stems = tokenize(phrase)
            if stems:
                excluded_phrase_stems.append(stems)

        all_stems = unique_stems + [
            value for value in excluded_stems if value not in display_by_stem
        ]
        tf_by_doc: dict[int, dict[str, int]] = defaultdict(dict)
        for doc_id, term, tf in self._storage.postings(all_stems, candidate_ids):
            tf_by_doc[doc_id][term] = tf

        contents_cache: dict[int, str] = {}
        if excluded_phrase_stems:
            contents_cache = self._storage.contents(candidate_ids)

        if excluded_stems or excluded_phrase_stems:
            kept: set[int] = set()
            for doc_id in candidate_ids:
                meta = metas[doc_id]
                doc_terms = tf_by_doc.get(doc_id, {})
                if excluded_stems and (
                    excluded_stems.intersection(doc_terms)
                    or excluded_stems.intersection(tokenize(meta.filename))
                ):
                    continue
                if excluded_phrase_stems:
                    tokens = tokenize_with_offsets(contents_cache.get(doc_id, ""))
                    if any(
                        count_sequence(tokens, stems) > 0
                        for stems in excluded_phrase_stems
                    ):
                        continue
                kept.add(doc_id)
            candidate_ids = kept

        if not candidate_ids:
            return self._no_hits(query, parsed, started)

        phrase_counts: dict[int, list[int]] = {}
        if phrase_pairs:
            if not contents_cache:
                contents_cache = self._storage.contents(candidate_ids)
            for doc_id in candidate_ids:
                tokens = tokenize_with_offsets(contents_cache.get(doc_id, ""))
                phrase_counts[doc_id] = [
                    count_sequence(tokens, stems) for _text, stems in phrase_pairs
                ]

        n_docs, avgdl = self._storage.corpus_stats()
        if n_docs == 0:
            return self._no_hits(query, parsed, started)
        df_map = self._storage.document_frequencies(unique_stems)

        ranked: list[_Ranked] = []
        for doc_id in candidate_ids:
            meta = metas[doc_id]
            doc_terms = tf_by_doc.get(doc_id, {})
            term_stats = [
                TermStats(
                    term=display_by_stem[value],
                    stem=value,
                    tf=doc_terms.get(value, 0),
                    df=df_map.get(value, 0),
                )
                for value in unique_stems
            ]
            counts = phrase_counts.get(doc_id, [0] * len(phrase_pairs))
            phrase_stats = [
                PhraseStats(
                    text=phrase_text,
                    occurrences=counts[index] if index < len(counts) else 0,
                    token_count=len(stems),
                )
                for index, (phrase_text, stems) in enumerate(phrase_pairs)
            ]
            result = score_document(
                n_docs=n_docs,
                doc_length=meta.token_count,
                avg_doc_length=avgdl,
                terms=term_stats,
                filename_stems=set(tokenize(meta.filename)),
                phrases=phrase_stats,
            )
            if result.score <= 0:
                continue
            match_count = sum(item.tf for item in term_stats) + sum(
                item.occurrences for item in phrase_stats
            )
            ranked.append(
                _Ranked(
                    doc_id=doc_id,
                    score=result.score,
                    contributions=result.contributions,
                    phrase_boost=result.phrase_boost,
                    title_boost=result.title_boost,
                    doc_length=meta.token_count,
                    match_count=match_count,
                )
            )

        ranked.sort(
            key=lambda item: (
                -item.score,
                metas[item.doc_id].filename.casefold(),
                item.doc_id,
            )
        )
        total_hits = len(ranked)
        if total_hits == 0:
            return self._no_hits(query, parsed, started)

        percentages = normalize_percentages([item.score for item in ranked])
        page = ranked[offset : offset + limit]

        page_contents: dict[int, str] = {}
        missing: list[int] = []
        for item in page:
            if item.doc_id in contents_cache:
                page_contents[item.doc_id] = contents_cache[item.doc_id]
            else:
                missing.append(item.doc_id)
        if missing:
            page_contents.update(self._storage.contents(missing))

        hits: list[SearchHit] = []
        for index, item in enumerate(page):
            meta = metas[item.doc_id]
            content = page_contents.get(item.doc_id, "")
            percent = percentages[offset + index]
            hits.append(
                SearchHit(
                    doc_id=item.doc_id,
                    path=meta.path,
                    relative_path=meta.relative_path,
                    filename=meta.filename,
                    size_bytes=meta.size_bytes,
                    modified_at=meta.modified_at,
                    score=item.score,
                    normalized_pct=percent,
                    match_count=item.match_count,
                    snippets=make_snippets(content, words, parsed.phrases),
                    score_breakdown=ScoreBreakdown(
                        total_score=item.score,
                        normalized_pct=percent,
                        doc_length=item.doc_length,
                        avg_doc_length=round(avgdl, 2),
                        phrase_boost=item.phrase_boost,
                        title_boost=item.title_boost,
                        terms=item.contributions,
                    ),
                )
            )

        return SearchResponse(
            query=query,
            parsed_phrases=list(parsed.phrases),
            parsed_terms=list(parsed.terms),
            excluded_terms=list(parsed.excluded_terms),
            total_hits=total_hits,
            duration_ms=round((time.perf_counter() - started) * 1000.0, 2),
            hits=hits,
            warning=parsed.warning,
        )

    # ----------------------------------------------------------------- helpers
    def _empty_response(
        self,
        query: str,
        parsed: ParsedQuery,
        started: float,
        warning: str | None,
        did_you_mean: str | None = None,
    ) -> SearchResponse:
        return SearchResponse(
            query=query,
            parsed_phrases=list(parsed.phrases),
            parsed_terms=list(parsed.terms),
            excluded_terms=list(parsed.excluded_terms),
            total_hits=0,
            duration_ms=round((time.perf_counter() - started) * 1000.0, 2),
            did_you_mean=did_you_mean,
            warning=warning,
        )

    def _no_hits(
        self, query: str, parsed: ParsedQuery, started: float
    ) -> SearchResponse:
        return self._empty_response(
            query,
            parsed,
            started,
            parsed.warning,
            self._suggest(query),
        )

    def _suggest(self, query: str) -> str | None:
        try:
            return suggest_query(query, self.vocabulary())
        except Exception:  # noqa: BLE001 - suggestions are a nicety, not a failure
            logger.exception("Fuzzy suggestion failed for %r", query)
            return None

    # --------------------------------------------------------------- documents
    def get_document(self, doc_id: int) -> DocumentContent | None:
        try:
            return self._storage.get_document(int(doc_id))
        except (TypeError, ValueError):
            return None

    # ------------------------------------------------------------------- stats
    def get_stats(self) -> IndexStats | None:
        stats = self._storage.get_stats()
        if stats is None:
            return None
        return stats.model_copy(update={"watcher_active": self.is_watching})

    def vocabulary(self) -> list[str]:
        with self._lock:
            if self._vocabulary_cache is None:
                self._vocabulary_cache = self._storage.vocabulary()
            return list(self._vocabulary_cache)

    # ----------------------------------------------------------------- watching
    @property
    def is_watching(self) -> bool:
        return self._watcher is not None and self._watcher.active

    def start_watching(self) -> bool:
        with self._lock:
            stats = self._storage.get_stats()
            if stats is None:
                return False
            folder = stats.folder_path
            if not folder or not os.path.isdir(folder):
                return False
            if self._watcher is not None and self._watcher.active:
                if self._watching_folder == folder:
                    return True
                self.stop_watching()

            watcher = FolderWatcher(
                folder,
                self._on_watch_event,
                debounce_seconds=self.debounce_seconds,
                ignored_paths=self._storage.sidecar_paths(),
            )
            if not watcher.start():
                return False
            self._watcher = watcher
            self._watching_folder = folder
            self._storage.set_stats(stats.model_copy(update={"watcher_active": True}))
            return True

    def stop_watching(self) -> None:
        watcher = self._watcher
        self._watcher = None
        self._watching_folder = None
        if watcher is not None:
            watcher.stop()
        stats = self._storage.get_stats()
        if stats is not None and stats.watcher_active:
            self._storage.set_stats(stats.model_copy(update={"watcher_active": False}))

    def _on_watch_event(self) -> None:
        folder = self._watching_folder
        if not folder:
            return
        try:
            self.index_folder(folder, incremental=True)
        except Exception:  # noqa: BLE001 - background work must not crash the app
            logger.exception("Live re-index failed for %s", folder)

    # ------------------------------------------------------------------ cleanup
    def delete_database(self) -> int:
        """Stop any folder watcher and delete the SQLite database files."""
        self.stop_watching()
        with self._lock:
            self._vocabulary_cache = None
            return self._storage.delete_database()

    def close(self) -> None:
        self.stop_watching()
        self._storage.close()

    def __enter__(self) -> MiniSearchEngine:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
