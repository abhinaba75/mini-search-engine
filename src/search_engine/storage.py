"""SQLite persistence: documents, an FTS5 index and an explainable postings map.

FTS5 does candidate retrieval and positional phrase verification.  The
``postings`` table stores (stem, doc_id, tf) so the Python BM25 scorer can
report real document frequencies and term frequencies instead of relying on
FTS5's tiny-corpus ``bm25()`` scores, which floor IDF at 1e-6.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Iterable, Sequence
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .contracts import DocumentContent, IndexStats, SkippedFile
from .ingestion import ExtractedDocument

logger = logging.getLogger(__name__)

# SQLite's conservative bound-variable cap is 999 per statement. Term-only
# queries use 900 placeholders. A postings query that also filters by doc_ids
# shares one statement between terms and IDs, so its term chunk drops to 500
# (500 terms + 400 doc IDs = 900) to stay under the same cap.
_MAX_TERM_CHUNK = 900
_MAX_TERM_CHUNK_WITH_DOCS = 500
_MAX_DOC_ID_CHUNK = 400
# Single-column lookups (document_meta, contents) have only IDs to bind.
_MAX_LOOKUP_ID_CHUNK = 500

_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folder TEXT NOT NULL,
    path TEXT NOT NULL UNIQUE,
    relative_path TEXT NOT NULL,
    filename TEXT NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    mtime REAL NOT NULL,
    size_bytes INTEGER NOT NULL,
    encoding TEXT NOT NULL,
    token_count INTEGER NOT NULL,
    modified_at TEXT NOT NULL,
    indexed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS postings (
    term TEXT NOT NULL,
    doc_id INTEGER NOT NULL,
    tf INTEGER NOT NULL,
    PRIMARY KEY (term, doc_id)
) WITHOUT ROWID;

CREATE INDEX IF NOT EXISTS idx_postings_doc ON postings(doc_id);
CREATE INDEX IF NOT EXISTS idx_documents_folder ON documents(folder);

CREATE TABLE IF NOT EXISTS skipped_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folder TEXT NOT NULL,
    path TEXT NOT NULL,
    filename TEXT NOT NULL,
    reason TEXT NOT NULL,
    detail TEXT NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(
    filename,
    body,
    tokenize='porter unicode61 remove_diacritics 2'
);

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


@dataclass(frozen=True, slots=True)
class DocumentMeta:
    doc_id: int
    path: str
    relative_path: str
    filename: str
    size_bytes: int
    modified_at: str
    token_count: int


@dataclass(frozen=True, slots=True)
class ScanOutcome:
    indexed_count: int
    unchanged_count: int
    removed_count: int


class Storage:
    """Thin, thread-safe SQLite wrapper (one connection per operation)."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path).expanduser()
        self._memory_uri: str | None = None
        self._keeper: sqlite3.Connection | None = None
        if str(self.db_path) == ":memory:":
            self._memory_uri = f"file:mini_search_{id(self):x}?mode=memory&cache=shared"
            self._open_memory()
            self._init_schema()
        elif self._has_db():
            self._init_schema()
        else:
            self._verify_fts5()

    # ---------------------------------------------------------------- plumbing
    def _open_memory(self) -> None:
        assert self._memory_uri is not None
        self._keeper = sqlite3.connect(
            self._memory_uri,
            uri=True,
            isolation_level=None,
            check_same_thread=False,
        )

    def close(self) -> None:
        """Release the keeper connection for an in-memory database."""
        keeper = self._keeper
        self._keeper = None
        if keeper is not None:
            keeper.close()

    def _has_db(self) -> bool:
        if self._memory_uri is not None:
            return True
        try:
            return self.db_path.is_file() and self.db_path.stat().st_size > 0
        except OSError:
            return False

    def sidecar_paths(self) -> tuple[Path, ...]:
        """Return the database path and its WAL, SHM and journal sidecars."""
        if self._memory_uri is not None:
            return ()
        base = str(self.db_path)
        return (
            self.db_path,
            Path(f"{base}-wal"),
            Path(f"{base}-shm"),
            Path(f"{base}-journal"),
        )

    @staticmethod
    def _verify_fts5() -> None:
        with closing(sqlite3.connect(":memory:")) as connection:
            try:
                connection.execute("CREATE VIRTUAL TABLE _fts5_check USING fts5(x)")
            except sqlite3.OperationalError as exc:  # pragma: no cover - FTS5 ships with CPython
                raise RuntimeError(
                    "SQLite FTS5 is required but unavailable in this Python build. "
                    "Use the bundled CPython 3.10+ build, which includes FTS5."
                ) from exc

    def _ensure_schema(self) -> None:
        if self._memory_uri is not None:
            return
        if not self._has_db():
            if self.db_path.parent:
                self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._init_schema()

    def database_size_bytes(self) -> int:
        """Return total bytes on disk for the SQLite database and its sidecars."""
        if self._memory_uri is not None:
            return 0
        total = 0
        for path in self.sidecar_paths():
            try:
                total += path.stat().st_size
            except OSError:
                pass
        return total

    def delete_database(self) -> int:
        """Delete the SQLite database and WAL/SHM sidecars, returning freed bytes."""
        if self._memory_uri is not None:
            self.close()
            self._open_memory()
            self._init_schema()
            return 0
        freed = 0
        for path in self.sidecar_paths():
            try:
                size = path.stat().st_size
            except OSError:
                size = 0
            path.unlink(missing_ok=True)
            freed += size
        return freed

    def _connect(self) -> sqlite3.Connection:
        if self._memory_uri is not None:
            if self._keeper is None:
                self._open_memory()
                self._init_schema()
            connection = sqlite3.connect(
                self._memory_uri,
                uri=True,
                timeout=30.0,
                isolation_level=None,
                check_same_thread=False,
            )
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA synchronous=NORMAL")
            connection.execute("PRAGMA busy_timeout=30000")
            return connection
        connection = sqlite3.connect(
            str(self.db_path), timeout=30.0, isolation_level=None
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=NORMAL")
        connection.execute("PRAGMA busy_timeout=30000")
        return connection

    def _init_schema(self) -> None:
        with closing(self._connect()) as connection:
            try:
                connection.executescript(_SCHEMA)
            except sqlite3.OperationalError as exc:  # pragma: no cover - FTS5 ships with CPython
                raise RuntimeError(
                    "SQLite FTS5 is required but unavailable in this Python build. "
                    "Use the bundled CPython 3.10+ build, which includes FTS5."
                ) from exc

    @staticmethod
    def _delete_ids(connection: sqlite3.Connection, ids: Sequence[int]) -> None:
        if not ids:
            return
        parameters = [(doc_id,) for doc_id in ids]
        connection.executemany("DELETE FROM postings WHERE doc_id = ?", parameters)
        connection.executemany("DELETE FROM docs_fts WHERE rowid = ?", parameters)
        connection.executemany("DELETE FROM documents WHERE id = ?", parameters)

    # -------------------------------------------------------------- indexing
    def apply_scan(
        self,
        folder: Path,
        documents: Sequence[ExtractedDocument],
        skipped: Sequence[SkippedFile],
        incremental: bool,
    ) -> ScanOutcome:
        folder_text = str(folder)
        incoming = {document.path for document in documents}
        self._ensure_schema()
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")

            # The app tracks one active folder.  Drop rows left by a previous one.
            other_ids = [
                row["id"]
                for row in connection.execute(
                    "SELECT id FROM documents WHERE folder != ?", (folder_text,)
                ).fetchall()
            ]
            self._delete_ids(connection, other_ids)

            existing_rows = connection.execute(
                "SELECT id, path, content_hash FROM documents WHERE folder = ?",
                (folder_text,),
            ).fetchall()
            existing = {
                row["path"]: (int(row["id"]), str(row["content_hash"]))
                for row in existing_rows
            }

            indexed_count = 0
            unchanged_count = 0
            removed_count = 0

            if not incremental:
                self._delete_ids(connection, [row["id"] for row in existing_rows])
                existing = {}
            else:
                # A file that is now unreadable or binary is absent from
                # ``documents``; drop its stale copy so search never returns
                # content the reader could not verify this scan.
                pruned = [
                    doc_id
                    for path, (doc_id, _hash) in existing.items()
                    if path not in incoming
                ]
                self._delete_ids(connection, pruned)
                removed_count = len(pruned)
                for path in [path for path in existing if path not in incoming]:
                    existing.pop(path, None)

            for document in documents:
                previous = existing.get(document.path)
                if previous is not None and previous[1] == document.content_hash:
                    unchanged_count += 1
                    continue
                if previous is not None:
                    self._delete_ids(connection, [previous[0]])

                cursor = connection.execute(
                    """
                    INSERT INTO documents (
                        folder, path, relative_path, filename, content,
                        content_hash, mtime, size_bytes, encoding, token_count,
                        modified_at, indexed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        folder_text,
                        document.path,
                        document.relative_path,
                        document.filename,
                        document.content,
                        document.content_hash,
                        document.mtime,
                        document.size_bytes,
                        document.encoding,
                        document.token_count,
                        document.modified_at,
                        datetime.now(tz=timezone.utc).isoformat(timespec="seconds"),
                    ),
                )
                doc_id = int(cursor.lastrowid or 0)
                connection.execute(
                    "INSERT INTO docs_fts(rowid, filename, body) VALUES (?, ?, ?)",
                    (doc_id, document.filename, document.content),
                )
                connection.executemany(
                    "INSERT INTO postings(term, doc_id, tf) VALUES (?, ?, ?)",
                    [
                        (term, doc_id, tf)
                        for term, tf in document.term_counts.items()
                    ],
                )
                indexed_count += 1

            connection.execute("DELETE FROM skipped_files")
            connection.executemany(
                """
                INSERT INTO skipped_files(folder, path, filename, reason, detail)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        folder_text,
                        item.path,
                        item.filename,
                        item.reason,
                        item.detail,
                    )
                    for item in skipped
                ],
            )

            connection.execute("COMMIT")
            return ScanOutcome(
                indexed_count=indexed_count,
                unchanged_count=unchanged_count,
                removed_count=removed_count,
            )
        except Exception:
            connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    # --------------------------------------------------------------- retrieval
    def fts_candidates(self, fts_query: str, limit: int = 20000) -> list[int]:
        if not fts_query or not self._has_db():
            return []
        with closing(self._connect()) as connection:
            try:
                rows = connection.execute(
                    """
                    SELECT rowid FROM docs_fts
                    WHERE docs_fts MATCH ?
                    ORDER BY rank
                    LIMIT ?
                    """,
                    (fts_query, limit),
                ).fetchall()
            except sqlite3.OperationalError:
                logger.exception("FTS5 rejected a generated query: %r", fts_query)
                return []
        return [int(row["rowid"]) for row in rows]

    def doc_ids_for_terms(self, terms: Sequence[str]) -> set[int]:
        ids: set[int] = set()
        if not terms or not self._has_db():
            return ids
        with closing(self._connect()) as connection:
            for chunk in _chunks(list(dict.fromkeys(terms)), _MAX_TERM_CHUNK):
                placeholders = ",".join("?" for _ in chunk)
                rows = connection.execute(
                    f"SELECT DISTINCT doc_id FROM postings WHERE term IN ({placeholders})",
                    chunk,
                ).fetchall()
                ids.update(int(row["doc_id"]) for row in rows)
        return ids

    def document_frequencies(self, terms: Sequence[str]) -> dict[str, int]:
        frequencies: dict[str, int] = {}
        if not terms or not self._has_db():
            return frequencies
        with closing(self._connect()) as connection:
            for chunk in _chunks(list(dict.fromkeys(terms)), _MAX_TERM_CHUNK):
                placeholders = ",".join("?" for _ in chunk)
                rows = connection.execute(
                    f"""
                    SELECT term, COUNT(*) AS df FROM postings
                    WHERE term IN ({placeholders})
                    GROUP BY term
                    """,
                    chunk,
                ).fetchall()
                for row in rows:
                    frequencies[str(row["term"])] = int(row["df"])
        return frequencies

    def postings(
        self,
        terms: Sequence[str],
        doc_ids: Iterable[int] | None = None,
    ) -> list[tuple[int, str, int]]:
        unique_terms = list(dict.fromkeys(terms))
        if not unique_terms or not self._has_db():
            return []
        rows_out: list[tuple[int, str, int]] = []
        with closing(self._connect()) as connection:
            if doc_ids is None:
                for term_chunk in _chunks(unique_terms, _MAX_TERM_CHUNK):
                    term_placeholders = ",".join("?" for _ in term_chunk)
                    rows = connection.execute(
                        f"""
                        SELECT doc_id, term, tf FROM postings
                        WHERE term IN ({term_placeholders})
                        """,
                        term_chunk,
                    ).fetchall()
                    rows_out.extend(
                        (int(row["doc_id"]), str(row["term"]), int(row["tf"]))
                        for row in rows
                    )
                return rows_out

            ids = list(dict.fromkeys(int(doc_id) for doc_id in doc_ids))
            if not ids:
                return []
            # Terms and doc IDs share this statement's parameter budget.
            for term_chunk in _chunks(unique_terms, _MAX_TERM_CHUNK_WITH_DOCS):
                term_placeholders = ",".join("?" for _ in term_chunk)
                for id_chunk in _chunks(ids, _MAX_DOC_ID_CHUNK):
                    id_placeholders = ",".join("?" for _ in id_chunk)
                    rows = connection.execute(
                        f"""
                        SELECT doc_id, term, tf FROM postings
                        WHERE term IN ({term_placeholders}) AND doc_id IN ({id_placeholders})
                        """,
                        [*term_chunk, *id_chunk],
                    ).fetchall()
                    rows_out.extend(
                        (int(row["doc_id"]), str(row["term"]), int(row["tf"]))
                        for row in rows
                    )
        return rows_out

    def corpus_stats(self) -> tuple[int, float]:
        if not self._has_db():
            return 0, 0.0
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS n, AVG(token_count) AS avgdl FROM documents"
            ).fetchone()
        if row is None:
            return 0, 0.0
        return int(row["n"] or 0), float(row["avgdl"] or 0.0)

    def document_meta(self, doc_ids: Iterable[int]) -> dict[int, DocumentMeta]:
        ids = list(dict.fromkeys(int(doc_id) for doc_id in doc_ids))
        if not ids or not self._has_db():
            return {}
        result: dict[int, DocumentMeta] = {}
        with closing(self._connect()) as connection:
            for chunk in _chunks(ids, _MAX_LOOKUP_ID_CHUNK):
                placeholders = ",".join("?" for _ in chunk)
                rows = connection.execute(
                    f"""
                    SELECT id, path, relative_path, filename, size_bytes,
                           modified_at, token_count
                    FROM documents WHERE id IN ({placeholders})
                    """,
                    chunk,
                ).fetchall()
                for row in rows:
                    result[int(row["id"])] = DocumentMeta(
                        doc_id=int(row["id"]),
                        path=str(row["path"]),
                        relative_path=str(row["relative_path"]),
                        filename=str(row["filename"]),
                        size_bytes=int(row["size_bytes"]),
                        modified_at=str(row["modified_at"]),
                        token_count=int(row["token_count"]),
                    )
        return result

    def contents(self, doc_ids: Iterable[int]) -> dict[int, str]:
        ids = list(dict.fromkeys(int(doc_id) for doc_id in doc_ids))
        if not ids or not self._has_db():
            return {}
        result: dict[int, str] = {}
        with closing(self._connect()) as connection:
            for chunk in _chunks(ids, _MAX_LOOKUP_ID_CHUNK):
                placeholders = ",".join("?" for _ in chunk)
                rows = connection.execute(
                    f"SELECT id, content FROM documents WHERE id IN ({placeholders})",
                    chunk,
                ).fetchall()
                for row in rows:
                    result[int(row["id"])] = str(row["content"])
        return result

    def get_document(self, doc_id: int) -> DocumentContent | None:
        if not self._has_db():
            return None
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM documents WHERE id = ?", (int(doc_id),)
            ).fetchone()
        if row is None:
            return None
        return DocumentContent(
            doc_id=int(row["id"]),
            path=str(row["path"]),
            relative_path=str(row["relative_path"]),
            filename=str(row["filename"]),
            encoding=str(row["encoding"]),
            size_bytes=int(row["size_bytes"]),
            word_count=int(row["token_count"]),
            content=str(row["content"]),
        )

    def vocabulary(self) -> list[str]:
        if not self._has_db():
            return []
        with closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT DISTINCT term FROM postings ORDER BY term"
            ).fetchall()
        return [str(row["term"]) for row in rows]

    def count_documents(self) -> int:
        if not self._has_db():
            return 0
        with closing(self._connect()) as connection:
            row = connection.execute("SELECT COUNT(*) AS n FROM documents").fetchone()
        return int(row["n"] or 0) if row is not None else 0

    def total_tokens(self, folder: str) -> int:
        if not self._has_db():
            return 0
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(token_count), 0) AS total FROM documents WHERE folder = ?",
                (folder,),
            ).fetchone()
        return int(row["total"] or 0) if row is not None else 0

    # -------------------------------------------------------------------- meta
    def set_stats(self, stats: IndexStats) -> None:
        self._ensure_schema()
        with closing(self._connect()) as connection:
            connection.execute(
                """
                INSERT INTO meta(key, value) VALUES ('last_stats', ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (stats.model_dump_json(),),
            )

    def get_stats(self) -> IndexStats | None:
        if not self._has_db():
            return None
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT value FROM meta WHERE key = 'last_stats'"
            ).fetchone()
        if row is None:
            return None
        try:
            return IndexStats.model_validate_json(str(row["value"]))
        except Exception:  # noqa: BLE001 - a corrupt stats blob must not break search
            logger.exception("Stored index stats could not be parsed")
            return None


def _chunks(items: Sequence[int] | Sequence[str], size: int) -> Iterable[list]:
    for start in range(0, len(items), size):
        yield list(items[start : start + size])
