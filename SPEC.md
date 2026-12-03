# Mini Search Engine — Specification (Stage 0, frozen)

A local full-text search engine over a folder of text notes. It indexes the
folder, answers word and exact-phrase queries, ranks results with an
explainable Lucene-BM25 scorer, and shows highlighted context snippets in a
zero-build web UI.

Python 3.10+ · SQLite FTS5 (stdlib) · FastAPI · zero-build HTML/CSS/JS.

## 1. Rubric coverage

| Requirement | How this project satisfies it |
| --- | --- |
| Working functionality | Recursive folder scan → persistent SQLite FTS5 index → word/phrase/`-exclude` queries → BM25-ranked hits with `<mark>` snippets and full-note preview. |
| Error handling | Ordered resilient reader (symlinks, size/empty guards, BOM-aware binary sniff, encoding cascade, per-file OS error capture) plus an FTS5 query parser that can never raise on user punctuation. Visible "Folder health: indexed · skipped" drawer. |
| Simple, usable UI | One command (`mini-search serve ./notes`) serves a single page: folder input, index button, instant debounced search, ranked cards, explain-ranked panel, document modal, skipped-files drawer, `/` and `Esc` shortcuts, watcher toggle. |
| Input & output | Folder path input; words, `"exact phrases"`, and `-excluded` terms; positive 0–100% relevance plus raw positive BM25 scores; exact, HTML-escaped previews. |
| Demo & explanation | `ranking.py` is a small, readable BM25 implementation; every hit exposes tf/df/IDF/length/phrase/title evidence; `scripts/generate_demo_corpus.py` builds a deterministic messy corpus for the live demo. |

## 2. Architecture

```
folder ──► ingestion.py ──► storage.py (SQLite: documents, docs_fts, postings, skipped_files)
                                   │
query ──► query_parser.py ──► candidate retrieval (FTS5 MATCH, safe)
                                   │
                                   ├─► ranking.py (Lucene BM25 + phrase/title boosts)
                                   ├─► snippets.py (HTML-escaped multi-window <mark>)
                                   ├─► fuzzy.py (rapidfuzz "Did you mean?")
                                   └─► engine.py (facade, SearchServiceProtocol)
                                                   │
                              api.py (FastAPI) ◄──┴──► cli.py
                                   │
                            frontend/ (index.html, styles.css, app.js)
```

The core engine is a Python facade over SQLite. There is no external daemon.
`watcher.py` uses watchdog for debounced live re-indexing.

## 3. Module ownership (see AGENTS.md)

| Module | Owner | Responsibility |
| --- | --- | --- |
| `contracts.py` | Stage 0 (frozen) | Pydantic models + `SearchServiceProtocol` |
| `textproc.py` | core | Unicode tokenizer, Porter stemmer, positions |
| `ingestion.py` | core | Recursive scanner, BOM/binary/encoding waterfall, SHA-256, skip diagnostics |
| `storage.py` | core | SQLite WAL schema, FTS5 + postings, incremental upsert/prune |
| `query_parser.py` | core | Quote-aware parser, safe FTS5 query builder, exclusions |
| `ranking.py` | core | Lucene BM25, phrase/title boosts, per-term breakdown |
| `snippets.py` | core | HTML-escaped, multi-window `<mark>` snippets |
| `fuzzy.py` | core | rapidfuzz suggestion over persisted vocabulary |
| `watcher.py` | core | 1.2 s debounced watchdog observer |
| `engine.py` | core | `MiniSearchEngine` implementing the protocol |
| `mock_engine.py` | api-ui | Deterministic in-memory mock for the API/UI branch |
| `api.py` | api-ui | FastAPI app, 7 endpoints, static frontend |
| `frontend/*` | api-ui | Zero-build single-page UI |
| `cli.py` | qa-eval | `index`, `search`, `serve`, `stats` commands |
| `scripts/*`, `tests/*`, `benchmarks/*` | qa-eval | Demo corpus, pytest suite, latency benchmark |
| `README.md`, `docs/*` | qa-eval | Quickstart, attribution, slide deck |

## 4. Indexing pipeline

For every candidate file (`os.walk(followlinks=False)`, pruned `.git`,
`node_modules`, `__pycache__`, `.venv` directories):

1. **Path hygiene** — broken symlink → `broken_symlink`; `IsADirectoryError`,
   `FileNotFoundError`, `PermissionError` → their skip reasons; any other
   `OSError` → `io_error`.
2. **Size guard** — > 10 MB → `file_too_large`; 0 bytes or whitespace-only →
   `empty_file` (BM25 must never see `dl == 0`).
3. **BOM-aware binary check** — inspect first 8 KiB. UTF-32 BOMs
   (`ff fe 00 00`, `00 00 fe ff`) are checked **before** UTF-16 BOMs
   (`ff fe`, `fe ff`); a declared BOM decodes directly. Otherwise NUL bytes or
   >30 % non-text control bytes (< 0x20 except `\t \n \r \f \x1b`) →
   `binary_file`.
4. **Encoding cascade** — strict `utf-8-sig` → `charset-normalizer` → `latin-1`.
   A total failure is `unreadable_encoding` (never crashes the scan).
5. **Index** — SHA-256 content hash, mtime, size, encoding, token count and the
   stemmed token stream go to SQLite. Unchanged files (same hash) are reported
   as `unchanged_count`; missing files are pruned (`removed_count`).

All skip decisions are persisted and shown in the UI. A scan never raises
because of one bad file.

## 5. Storage

SQLite database at `--db` / `MINI_SEARCH_DB` (default `.index/mini_search.db`),
WAL mode, one connection per operation (safe from API threadpool + watcher).

- `documents(id, folder, path UNIQUE, relative_path, filename, content,
  content_hash, mtime, size_bytes, encoding, token_count, indexed_at)`
- `docs_fts(filename, body)` — FTS5 `tokenize='porter unicode61 remove_diacritics 2'`,
  rowid = `documents.id`, used for candidate retrieval and positional phrases.
- `postings(term, doc_id, tf)` — our own stemmed inverted index used for the
  explainable BM25 statistics (`df`, `tf`, `dl`, `avgdl`).
- `skipped_files(...)` — per-folder diagnostics.
- `meta(key, value)` — last `IndexStats` snapshot.

Writes for one scan are one transaction, so searches never see a half-indexed
folder.

## 6. Query language and safety

| Input | Meaning |
| --- | --- |
| `search engine` | any of the terms may match; ranked by BM25 |
| `"search engine"` | exact positional phrase (FTS5 phrase verification) |
| `-draft` | exclude documents containing `draft` |
| `"exact phrase" -old` | combination |
| blank / spaces | zero hits + friendly warning, never an error |
| `c++`, `foo-bar`, `NEAR("x"`, `AND OR NOT`, `title:hack`, unbalanced quotes | literal, safe, zero crashes |

Every user token is normalized and every FTS5 clause is a double-quoted
literal with internal quotes doubled (`"` → `""`). Raw user text is **never**
interpolated into `MATCH`. Unbalanced quotes are stripped with a warning.
Exclusions are applied in Python, not via FTS5 operators.

Stable helper API for tests:

```python
parse_query(raw: str) -> ParsedQuery   # .terms .phrases .excluded_terms .excluded_phrases .warning .to_fts_query()
tokenize(text: str) -> list[str]       # normalized + Porter-stemmed
stem(word: str) -> str
```

## 7. Ranking (Lucene BM25, positive IDF)

For each query term *t* and document *d*:

```
IDF(t)   = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))
score(t) = IDF(t) * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * dl / avgdl))
k1 = 1.2, b = 0.75
```

- `N` = indexed documents, `df` = documents containing the stem, `tf` = stem
  occurrences in the document, `dl` = document token count, `avgdl` = mean.
- IDF is strictly positive, so scores never collapse to `-0.000` on a 4–5 file
  grading folder. Boundary check: `N=1, df=1, tf=3, dl=avgdl=10` →
  `0.4521` (asserted in tests).
- **Phrase boost** = `0.5 × phrase_length × occurrences` for each parsed phrase.
- **Title boost** = `0.5 × sum(IDF(term))` for query terms present in the
  filename.
- Hits are sorted by score desc, then filename asc, then doc_id asc.
- `normalized_pct = 100 × score / top_score` (0.0 when the top score is 0).
- Every hit carries `ScoreBreakdown` with per-term `tf`, `df`, `idf`,
  `bm25_score`, doc length, average length, phrase and title boosts.

Phrase queries are filtered positionally: only documents where the full
sequence of phrase tokens occurs consecutively are returned.

## 8. Snippets

Two non-overlapping ~180-character windows centered on the densest cluster of
query matches per document. Text is **HTML-escaped first**; only `<mark>` and
`</mark>` are added as markup. Phrase matches are highlighted as a whole.
Notes containing `<script>` or `vector<int>` render literally and safely.

## 9. REST API (7 endpoints)

`GET /api/health` → `{"status":"ok","indexed":true}`

`POST /api/index` body `{"folder_path": "...", "incremental": true}` →
`IndexStats`; `400` when the path is missing or not a directory.

`GET /api/stats` → `IndexStats` or `{"indexed": false}` before the first index.

`GET /api/search?q=...&limit=20&offset=0` → `SearchResponse`.
Blank `q` returns 200 with `total_hits: 0` and a warning. Malformed punctuation
never yields a 500. `limit` is clamped to 1–100, `offset` ≥ 0.

`GET /api/documents/{doc_id}` → `DocumentContent`; `404` when missing.

`POST /api/watcher` body `{"enabled": true}` → `{"watcher_active": true}`;
`409` when no folder has been indexed.

`GET /` → `frontend/index.html`; static assets at `/static/*`.

All models are the frozen ones in `contracts.py`.

## 10. UI behavior

- Header: folder path input, **Index folder** button, folder-health badge
  (`N indexed · M skipped`, opens diagnostics drawer), watcher toggle.
- Search field with 200 ms debounce, `/` focus shortcut, `Esc` closes
  overlays. Word, `"phrase"` and `-exclude` syntax supported.
- Result cards: rank, filename, relative path, relevance bar + 0–100 %,
  raw positive BM25, `<mark>` snippets, expandable **"Why this ranked"**
  table, click to open the full note in a modal.
- States: not indexed, indexing, zero hits, error toast.
- Skipped-files drawer groups by reason with human-readable details.
- No build step, no external network assets, no framework.

## 11. CLI

```
mini-search index  <folder> [--db PATH] [--full]
mini-search search "<query>" [--limit N] [--db PATH]
mini-search serve  [folder] [--host 127.0.0.1] [--port 8000] [--db PATH] [--watch]
mini-search stats  [--db PATH]
```

`serve` optionally indexes the folder on startup. Terminal output is plain
text with ANSI accents; snippets are HTML tags stripped.

## 12. Non-goals

No authentication, user accounts, Docker, external database/server, vector
embeddings, cloud/LLM calls, npm/React build, crawling the web, or PDF/Office
extraction. Text notes only.

## 13. Acceptance checks

1. `pytest` green (parser, ranking, ingestion, snippets/XSS, API, integration).
2. `python scripts/generate_demo_corpus.py` then `mini-search index demo_notes`
   reports indexed + skipped counts without crashing.
3. `"exact phrase"`, `c++`, `foo-bar`, `NEAR("x"`, blank query → no 500s.
4. `GET /api/search?q=algoritm` returns a `did_you_mean` suggestion when the
   vocabulary contains `algorithm`.
5. UI renders ranked snippets, the score breakdown, the skipped drawer and the
   document modal against the real engine.

## 14. Attribution

- SQLite FTS5 — built-in SQLite extension (public domain), used for storage,
  stemming, candidate retrieval and positional phrase matching.
- BM25 formulation — Lucene's `BM25Similarity` (Apache-2.0), following the
  compact pattern of `alexmolas/microsearch` (MIT).
- FastAPI (MIT), uvicorn (BSD), Pydantic (MIT), charset-normalizer (MIT),
  rapidfuzz (MIT), watchdog (Apache-2.0), pytest (MIT), httpx (BSD).
- Porter stemmer — the public-domain 1980 algorithm by Martin Porter,
  re-implemented here for consistent Python-side term statistics.
