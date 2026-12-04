"""Deterministic in-memory mock engine for the API/UI branch.

Implements :class:`~search_engine.contracts.SearchServiceProtocol` without
SQLite or the real core modules, so the REST layer and frontend can be built
and verified before the engine lands.  The mock uses a fixed five-note corpus
and mirrors the Lucene-BM25 formula from ``SPEC.md`` (positive IDF, k1 = 1.2,
b = 0.75, phrase and filename boosts) so its numbers look like the real thing.
"""

from __future__ import annotations

import difflib
import html
import math
import re
from collections import Counter
from dataclasses import dataclass

from .contracts import (
    DocumentContent,
    IndexStats,
    ScoreBreakdown,
    SearchHit,
    SearchResponse,
    SkippedFile,
    TermContribution,
)

K1 = 1.2
B = 0.75

_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)
_QUOTED_RE = re.compile(r'"([^"]*)"')


@dataclass(frozen=True)
class _Note:
    doc_id: int
    filename: str
    relative_path: str
    content: str
    modified_at: str = "2026-11-28T09:14:00"
    encoding: str = "utf-8"

    @property
    def size_bytes(self) -> int:
        return len(self.content.encode("utf-8"))


_NOTES: tuple[_Note, ...] = (
    _Note(
        doc_id=1,
        filename="bm25-explained.md",
        relative_path="bm25-explained.md",
        content="""# BM25: the search ranking function

BM25 is the ranking function behind every result card. For each query term it
multiplies an inverse document frequency (IDF) weight by a saturated term
frequency.

The IDF formula is ln(1 + (N - df + 0.5) / (df + 0.5)). Unlike raw SQLite
FTS5 bm25(), this stays positive on a five-note folder, so a score never
rounds to negative zero. Term frequency saturates with k1 = 1.2, and b = 0.75
normalizes for document length: a long note cannot win by repeating a word.

An exact phrase boost is added on top when the query is quoted, and a filename
match gives the title boost.
""",
    ),
    _Note(
        doc_id=2,
        filename="sqlite-fts5-notes.txt",
        relative_path="sqlite-fts5-notes.txt",
        content="""SQLite FTS5 search notes

The docs_fts table uses the porter unicode61 tokenizer with remove_diacritics 2.
It stores token positions, which makes an exact phrase query a real positional
match instead of a bag of words.

FTS5 holds the inverted index; our Python ranking module recomputes Lucene
BM25 from the persisted postings so every score is explainable. The database
is a single .db file with WAL mode enabled, and candidate retrieval is always a
safe, quoted query.
""",
    ),
    _Note(
        doc_id=3,
        filename="query-safety.md",
        relative_path="query-safety.md",
        content="""# Safe queries

Raw user text must never reach the FTS5 MATCH parser. Inputs such as c++,
foo-bar, NEAR("x", AND OR NOT, title:hack, a*b:c and unbalanced quotes make
SQLite raise OperationalError.

The query parser strips dangling quotes, tokenizes words and wraps every
literal in double quotes, doubling internal quotes. A term such as c++ becomes
a quoted token, -draft becomes an exclusion, and a blank query returns a
friendly warning instead of an exception.

A phrase such as "exact phrase" is passed as a quoted FTS5 phrase, so matching
is positional. That is how exact phrase search stays honest and crash free.
""",
    ),
    _Note(
        doc_id=4,
        filename="ingestion-notes.txt",
        relative_path="ingestion-notes.txt",
        content="""Reading messy folders

A note folder is never tidy. The reader checks UTF-32 and UTF-16 byte order
marks before it looks for NUL bytes, because a UTF-16 note contains NUL bytes
in plain ASCII text. After the BOM check it sniffs for binary content, then
tries strict UTF-8, charset-normalizer, and latin-1 as a last resort.

Empty files, whitespace-only files, permission errors, broken symlinks and
oversized notes are recorded as skipped files with a visible reason. One bad
file never aborts the scan, and every skip is clickable in the folder health
drawer.
""",
    ),
    _Note(
        doc_id=5,
        filename="search-engine-architecture.md",
        relative_path="search-engine-architecture.md",
        content="""# Search engine architecture

ingestion.py scans the folder and storage.py writes three tables: documents,
docs_fts (SQLite FTS5) and postings. query_parser.py builds a safe query,
ranking.py scores candidates with Lucene BM25, snippets.py returns escaped
mark windows, and engine.py ties it together behind one protocol.

FastAPI exposes seven endpoints and serves a zero-build frontend. A watchdog
observer debounces changes and re-indexes automatically.

The word algorithm appears here on purpose for the did-you-mean demo, right
next to the search engine overview.
""",
    ),
)

_SKIPPED: tuple[SkippedFile, ...] = (
    SkippedFile(
        path="./demo_notes/empty.txt",
        filename="empty.txt",
        reason="empty_file",
        detail="0 bytes — nothing to index.",
    ),
    SkippedFile(
        path="./demo_notes/scan.png.txt",
        filename="scan.png.txt",
        reason="binary_file",
        detail="NUL byte found at offset 12 after the BOM check.",
    ),
    SkippedFile(
        path="./demo_notes/private-diary.txt",
        filename="private-diary.txt",
        reason="permission_denied",
        detail="[Errno 13] Permission denied while opening the file.",
    ),
    SkippedFile(
        path="./demo_notes/old-link.txt",
        filename="old-link.txt",
        reason="broken_symlink",
        detail="Symlink target no longer exists.",
    ),
    SkippedFile(
        path="./demo_notes/huge-export.txt",
        filename="huge-export.txt",
        reason="file_too_large",
        detail="12.4 MB exceeds the 10 MB file limit.",
    ),
)


def _tokenize(text: str) -> list[str]:
    """Lowercase word tokens (letters/digits only), matching the core tokenizer."""
    return [match.casefold() for match in _WORD_RE.findall(text)]


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        key = item.casefold()
        if key and key not in seen:
            seen.add(key)
            result.append(item)
    return result


def _parse_query(raw: str) -> tuple[list[str], list[str], list[str]]:
    """Return (phrases, terms, excluded_terms) without ever raising."""
    phrases = [p.strip() for p in _QUOTED_RE.findall(raw) if p.strip()]
    remainder = _QUOTED_RE.sub(" ", raw)
    terms: list[str] = []
    excluded: list[str] = []
    for chunk in remainder.split():
        negated = chunk.startswith("-") and len(chunk) > 1
        text = chunk[1:] if negated else chunk
        for word in _tokenize(text):
            (excluded if negated else terms).append(word)
    return _dedupe(phrases), _dedupe(terms), _dedupe(excluded)


def _merge_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _render_window(
    text: str, start: int, end: int, spans: list[tuple[int, int]]
) -> str:
    pieces: list[tuple[str, bool]] = []
    cursor = start
    for span_start, span_end in spans:
        if span_end <= start or span_start >= end:
            continue
        span_start = max(span_start, start)
        span_end = min(span_end, end)
        if span_start > cursor:
            pieces.append((text[cursor:span_start], False))
        pieces.append((text[span_start:span_end], True))
        cursor = span_end
    if cursor < end:
        pieces.append((text[cursor:end], False))

    rendered: list[str] = []
    for chunk, marked in pieces:
        safe = re.sub(r"\s+", " ", html.escape(chunk, quote=False))
        if not safe:
            continue
        rendered.append(f"<mark>{safe}</mark>" if marked else safe)

    prefix = "… " if start > 0 else ""
    suffix = " …" if end < len(text) else ""
    body = "".join(rendered).strip()
    return f"{prefix}{body}{suffix}" if body else ""


def _make_snippets(
    text: str, terms: list[str], phrases: list[str], limit: int = 2, window: int = 180
) -> list[str]:
    """HTML-escaped windows around the densest matches, with only <mark> markup."""
    if not text.strip():
        return []
    folded = text.casefold()
    spans: list[tuple[int, int]] = []
    for phrase in phrases:
        needle = phrase.casefold()
        position = folded.find(needle)
        while position != -1:
            spans.append((position, position + len(needle)))
            position = folded.find(needle, position + max(1, len(needle)))
    for term in terms:
        pattern = re.compile(rf"\b{re.escape(term)}\b")
        for match in pattern.finditer(folded):
            spans.append((match.start(), match.end()))

    merged = _merge_spans(spans)
    snippets: list[str] = []
    used: list[tuple[int, int]] = []
    for start, end in merged:
        if len(snippets) >= limit:
            break
        window_start = max(0, start - 70)
        window_end = min(len(text), max(end + 110, window_start + window))
        if any(
            not (window_end <= used_start or window_start >= used_end)
            for used_start, used_end in used
        ):
            continue
        used.append((window_start, window_end))
        snippet = _render_window(text, window_start, window_end, merged)
        if snippet:
            snippets.append(snippet)

    if not snippets:
        fallback = _render_window(text, 0, min(len(text), window), [])
        return [fallback] if fallback else []
    return snippets


class MockSearchEngine:
    """Deterministic five-note stand-in for :class:`MiniSearchEngine`."""

    def __init__(self, folder_path: str = "./demo_notes") -> None:
        self._folder = folder_path
        self._stats: IndexStats | None = None
        self._watching = False
        self._vocabulary: list[str] = sorted(
            {
                token
                for note in _NOTES
                for token in _tokenize(f"{note.filename} {note.content}")
            }
        )

    # ------------------------------------------------------------------ index
    def index_folder(self, folder_path: str, incremental: bool = True) -> IndexStats:
        self._folder = folder_path or self._folder
        folder_prefix = self._folder.rstrip("/")
        skipped = [
            item.model_copy(update={"path": f"{folder_prefix}/{item.filename}"})
            for item in _SKIPPED
        ]
        self._stats = IndexStats(
            folder_path=self._folder,
            total_scanned=len(_NOTES) + len(skipped),
            indexed_count=len(_NOTES),
            skipped_count=len(skipped),
            unchanged_count=0,
            removed_count=0,
            total_tokens=sum(len(_tokenize(note.content)) for note in _NOTES),
            duration_ms=41.2,
            watcher_active=self._watching,
            skipped_files=skipped,
        )
        return self._stats

    # ----------------------------------------------------------------- search
    def search(self, query: str, limit: int = 20, offset: int = 0) -> SearchResponse:
        if not query or not query.strip():
            return SearchResponse(
                query=query,
                warning="Enter a word or phrase to search.",
                duration_ms=2.6,
            )
        if self._stats is None:
            return SearchResponse(
                query=query,
                warning="No folder has been indexed yet.",
                duration_ms=2.6,
            )

        phrases, terms, excluded = _parse_query(query)
        scoring_terms = _dedupe(
            terms + [token for phrase in phrases for token in _tokenize(phrase)]
        )
        limit = max(1, min(int(limit), 100))
        offset = max(0, int(offset))

        if not scoring_terms and not phrases:
            return SearchResponse(
                query=query,
                warning="That query contains no searchable letters or digits.",
                duration_ms=2.6,
            )

        notes = list(_NOTES)
        corpus_size = len(notes)
        tokens_by_note = {note.doc_id: _tokenize(note.content) for note in notes}
        filename_tokens = {
            note.doc_id: set(_tokenize(note.filename)) for note in notes
        }
        token_sets = {doc_id: set(tokens) for doc_id, tokens in tokens_by_note.items()}
        document_frequency = {
            term: sum(1 for doc_id in token_sets if term in token_sets[doc_id])
            for term in scoring_terms
        }
        idf = {
            term: math.log(
                1
                + (corpus_size - document_frequency[term] + 0.5)
                / (document_frequency[term] + 0.5)
            )
            for term in scoring_terms
        }
        avg_length = (
            sum(len(tokens) for tokens in tokens_by_note.values()) / corpus_size
            if corpus_size
            else 0.0
        )

        scored: list[tuple[float, _Note, list[TermContribution], int, int]] = []
        for note in notes:
            tokens = tokens_by_note[note.doc_id]
            counts = Counter(tokens)
            names = filename_tokens[note.doc_id]
            if excluded and any(
                term in token_sets[note.doc_id] or term in names for term in excluded
            ):
                continue

            folded = note.content.casefold()
            phrase_counts: list[tuple[str, int, int]] = []
            for phrase in phrases:
                occurrences = folded.count(phrase.casefold())
                if occurrences:
                    phrase_counts.append((phrase, occurrences, len(_tokenize(phrase))))
            if phrases and len(phrase_counts) != len(phrases):
                continue

            term_hits = [
                term
                for term in scoring_terms
                if counts.get(term, 0) > 0 or term in names
            ]
            if not phrases and not term_hits:
                continue

            doc_length = len(tokens)
            contributions: list[TermContribution] = []
            term_score = 0.0
            for term in scoring_terms:
                tf = counts.get(term, 0)
                if tf and avg_length:
                    denominator = tf + K1 * (1 - B + B * (doc_length / avg_length))
                    bm25 = idf[term] * (tf * (K1 + 1)) / denominator
                else:
                    bm25 = 0.0
                term_score += bm25
                contributions.append(
                    TermContribution(
                        term=term,
                        tf=tf,
                        df=document_frequency[term],
                        idf=round(idf[term], 6),
                        bm25_score=round(bm25, 6),
                    )
                )

            title_boost = 0.5 * sum(
                idf[term] for term in scoring_terms if term in names
            )
            phrase_boost = sum(
                0.5 * word_count * occurrences
                for _phrase, occurrences, word_count in phrase_counts
            )
            total = term_score + title_boost + phrase_boost
            if total <= 0:
                continue

            match_count = sum(counts.get(term, 0) for term in scoring_terms) + sum(
                occurrences for _phrase, occurrences, _words in phrase_counts
            )
            scored.append(
                (round(total, 6), note, contributions, doc_length, match_count)
            )

        scored.sort(key=lambda item: (-item[0], item[1].filename, item[1].doc_id))
        top_score = scored[0][0] if scored else 0.0
        total_hits = len(scored)
        page = scored[offset : offset + limit]

        hits: list[SearchHit] = []
        for score, note, contributions, doc_length, match_count in page:
            normalized = round(100.0 * score / top_score, 1) if top_score > 0 else 0.0
            phrase_boost = sum(
                0.5 * len(_tokenize(phrase)) * note.content.casefold().count(phrase.casefold())
                for phrase in phrases
            )
            title_boost = 0.5 * sum(
                idf[term]
                for term in scoring_terms
                if term in filename_tokens[note.doc_id]
            )
            hits.append(
                SearchHit(
                    doc_id=note.doc_id,
                    path=f"{self._folder.rstrip('/')}/{note.relative_path}",
                    relative_path=note.relative_path,
                    filename=note.filename,
                    size_bytes=note.size_bytes,
                    modified_at=note.modified_at,
                    score=score,
                    normalized_pct=normalized,
                    match_count=match_count,
                    snippets=_make_snippets(note.content, scoring_terms, phrases),
                    score_breakdown=ScoreBreakdown(
                        total_score=score,
                        normalized_pct=normalized,
                        doc_length=doc_length,
                        avg_doc_length=round(avg_length, 2),
                        phrase_boost=round(phrase_boost, 6),
                        title_boost=round(title_boost, 6),
                        terms=contributions,
                    ),
                )
            )

        return SearchResponse(
            query=query,
            parsed_phrases=phrases,
            parsed_terms=terms,
            excluded_terms=excluded,
            total_hits=total_hits,
            duration_ms=2.6,
            did_you_mean=self._suggest(query) if total_hits == 0 else None,
            hits=hits,
        )

    def _suggest(self, query: str) -> str | None:
        _phrases, terms, _excluded = _parse_query(query)
        if not terms:
            return None
        vocabulary = self._vocabulary
        changed = False
        suggestion: list[str] = []
        for term in terms:
            if term in vocabulary:
                suggestion.append(term)
                continue
            match = difflib.get_close_matches(term, vocabulary, n=1, cutoff=0.72)
            if match:
                suggestion.append(match[0])
                changed = True
            else:
                suggestion.append(term)
        return " ".join(suggestion) if changed else None

    # --------------------------------------------------------------- documents
    def get_document(self, doc_id: int) -> DocumentContent | None:
        note = next((item for item in _NOTES if item.doc_id == doc_id), None)
        if note is None:
            return None
        return DocumentContent(
            doc_id=note.doc_id,
            path=f"{self._folder.rstrip('/')}/{note.relative_path}",
            relative_path=note.relative_path,
            filename=note.filename,
            encoding=note.encoding,
            size_bytes=note.size_bytes,
            word_count=len(_WORD_RE.findall(note.content)),
            content=note.content,
        )

    def get_stats(self) -> IndexStats | None:
        return self._stats

    # ---------------------------------------------------------------- watching
    def start_watching(self) -> bool:
        if self._stats is None:
            return False
        self._watching = True
        self._stats.watcher_active = True
        return True

    def stop_watching(self) -> None:
        self._watching = False
        if self._stats is not None:
            self._stats.watcher_active = False

    def delete_database(self) -> int:
        self._watching = False
        self._stats = None
        return 0
