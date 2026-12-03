"""Frozen shared contracts for the Mini Search Engine.

This module is Stage 0 ground truth.  Every branch (core engine, API/UI, QA)
codes against these models and this protocol.  It is read-only after Stage 0:
change a contract only by explicit agreement across all branches.
"""

from __future__ import annotations

from typing import Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field

SkipReason = Literal[
    "empty_file",
    "permission_denied",
    "binary_file",
    "unreadable_encoding",
    "file_too_large",
    "broken_symlink",
    "io_error",
]


class SkippedFile(BaseModel):
    """One file the reader deliberately did not index, with a visible reason."""

    path: str
    filename: str
    reason: SkipReason
    detail: str


class IndexStats(BaseModel):
    """Result of one folder scan / re-index."""

    folder_path: str
    total_scanned: int = 0
    indexed_count: int = 0
    skipped_count: int = 0
    unchanged_count: int = 0
    removed_count: int = 0
    total_tokens: int = 0
    duration_ms: float = 0.0
    watcher_active: bool = False
    skipped_files: list[SkippedFile] = Field(default_factory=list)


class TermContribution(BaseModel):
    """Per-query-term BM25 evidence shown in the 'Why this ranked' panel."""

    term: str
    tf: int
    df: int
    idf: float
    bm25_score: float


class ScoreBreakdown(BaseModel):
    total_score: float
    normalized_pct: float
    doc_length: int
    avg_doc_length: float
    phrase_boost: float = 0.0
    title_boost: float = 0.0
    terms: list[TermContribution] = Field(default_factory=list)


class SearchHit(BaseModel):
    doc_id: int
    path: str
    relative_path: str
    filename: str
    size_bytes: int
    modified_at: str
    score: float
    normalized_pct: float
    match_count: int
    snippets: list[str] = Field(default_factory=list)
    score_breakdown: ScoreBreakdown


class SearchResponse(BaseModel):
    query: str
    parsed_phrases: list[str] = Field(default_factory=list)
    parsed_terms: list[str] = Field(default_factory=list)
    excluded_terms: list[str] = Field(default_factory=list)
    total_hits: int = 0
    duration_ms: float = 0.0
    did_you_mean: str | None = None
    hits: list[SearchHit] = Field(default_factory=list)
    warning: str | None = None


class DocumentContent(BaseModel):
    doc_id: int
    path: str
    relative_path: str
    filename: str
    encoding: str
    size_bytes: int
    word_count: int
    content: str


class IndexRequest(BaseModel):
    folder_path: str
    incremental: bool = True


class WatcherRequest(BaseModel):
    enabled: bool


class WatcherState(BaseModel):
    watcher_active: bool


class HealthResponse(BaseModel):
    status: str = "ok"
    indexed: bool = False


@runtime_checkable
class SearchServiceProtocol(Protocol):
    """The single seam between the core engine, the API and the mock engine."""

    def index_folder(self, folder_path: str, incremental: bool = True) -> IndexStats: ...

    def search(self, query: str, limit: int = 20, offset: int = 0) -> SearchResponse: ...

    def get_document(self, doc_id: int) -> DocumentContent | None: ...

    def get_stats(self) -> IndexStats | None: ...

    def start_watching(self) -> bool: ...

    def stop_watching(self) -> None: ...
