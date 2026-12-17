# Mini Search Engine

A local, explainable full-text search engine over a folder of notes, documents
and source code.

**Python 3.10+ · SQLite FTS5 · Lucene BM25 · FastAPI · zero-build HTML/CSS/JS**

Point it at a folder, index it, and search with words, `"exact phrases"` and
`-exclusions`. Every result shows an HTML-safe highlighted preview and a
"Why this ranked" panel with the actual tf, df, IDF and BM25 evidence.

No daemon. No Docker. No external database. One SQLite file and one command.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

python scripts/generate_demo_corpus.py     # deterministic messy demo folder
mini-search serve demo_notes --watch       # http://127.0.0.1:8000
```

The demo folder contains 25 topical notes, six tricky-but-valid files
(UTF-16 BOM, Latin-1 accents, nested folders, literal `<script>` text, a
dense/sparse ranking pair) and five files that a resilient reader must skip
and explain (empty, whitespace-only, fake PNG, chmod-000, broken symlink).

## What's new in v1.1.5

- "Did you mean?" suggestions keep quotes, exclusions, clause order, and the
  spelling and accents of known words. Exclusion-only queries get suggestions too.
- Password-protected PDFs are skipped with a clear message, and Word tabs and
  line breaks stay word separators instead of joining adjacent words.
- The watcher ignores the index database, its WAL/SHM/journal sidecars, hidden
  folders below the watched root, and cache or dependency folders. A watched
  root inside a hidden parent such as `~/.notes` still works.
- The CLI reports a corrupt database with a clear error and exit status 1
  instead of a traceback.
- The README documents `MINI_SEARCH_DB`, `MINI_SEARCH_FRONTEND` and every REST
  endpoint, including `DELETE /api/index`. CI runs the 220-test suite on Python
  3.10, 3.11 and 3.12.

## What gets indexed

The reader accepts these files recursively and ignores everything else:

| Kind | Extensions | How the text is obtained |
| --- | --- | --- |
| Notes | `.txt` `.md` `.markdown` `.text` `.rst` `.log` `.org` `.csv` `.tsv` | decoded directly: BOM → strict UTF-8 → charset detection → Latin-1 |
| Web | `.html` `.htm` `.xhtml` | tags, `<script>` and `<style>` stripped |
| Office | `.docx` | `w:t` runs read from `word/document.xml` inside the ZIP |
| PDF | `.pdf` | page text via `pypdf`; scanned PDFs are reported, not OCR'd |
| Code and structured text | `.py` `.js` `.ts` `.tsx` `.jsx` `.go` `.rs` `.java` `.c` `.h` `.cpp` `.cs` `.rb` `.php` `.swift` `.sql` `.sh` `.json` `.yaml` `.toml` `.xml` `.css` and more | read verbatim |

Images (`.png`, `.jpg`, …) hold no text and are skipped silently. Full-text
search of images or scanned PDFs needs OCR, which is deliberately not bundled.

## Desktop app

A native window is available for macOS, Windows and Linux. It uses the same
engine and the same zero-build interface behind a secured loopback server:

```bash
pip install -r desktop/requirements.txt
python -m desktop.app
```

The desktop shell adds a native folder picker, native note actions, a
single-instance guard, per-user data, a per-launch session token and a
`--self-test` that runs without a display. Packaging and the four-runner CI
matrix are documented in [`desktop/README.md`](desktop/README.md). Prebuilt
archives for every platform are attached to the
[latest release](https://github.com/abhinaba75/mini-search-engine/releases);
they are unsigned, so verify them against `SHA256SUMS.txt` before running.

## Why this design

| Evaluation concern | Implementation |
| --- | --- |
| Working functionality | Recursive scan → persistent FTS5 index → word/phrase/exclusion queries → BM25-ranked hits with `<mark>` snippets and a full-note modal |
| Error handling | Ordered reader (symlink → size/empty → BOM-aware binary sniff → encoding cascade → per-file OS errors), visible folder-health drawer, and an FTS5 parser that cannot crash on user punctuation |
| Simple, usable UI | One command, one page; instant debounced search, relevance bars, score explainer, skipped-files drawer, `/` and `Esc` shortcuts, watcher toggle |
| Input & output | Folder path + one-click re-index; 0–100% normalized relevance and positive raw BM25; exact, escaped previews |
| Demo & explanation | A small, readable ranking module with the formula in the code, per-hit evidence, and a deterministic messy corpus for the live walkthrough |

## Architecture

```
notes folder
     │
     ▼
ingestion.py ── symlink/size guards ── BOM check ── binary sniff ── encoding cascade
     │                                                        └── skipped_files
     ▼
storage.py ── SQLite WAL: documents · postings · docs_fts (FTS5 porter unicode61)
     │
query ──► query_parser.py ──► safe quoted MATCH ──► candidate ids
                                                    │
                     ranking.py (Lucene BM25 + phrase/title boosts)
                     snippets.py (escaped multi-window <mark>)
                     fuzzy.py (rapidfuzz did-you-mean)
                                                    │
                              engine.py (SearchServiceProtocol)
                                   │                      │
                              api.py (FastAPI)        cli.py
                                   │
                              frontend/ (zero-build)
```

FTS5 handles persistence, Porter stemming, candidate retrieval and positional
phrase verification. A separate `postings` table stores `(stem, doc_id, tf)` so
the Python scorer can report real document frequencies and term frequencies,
and the two structures are always derived from the same tokenizer.

## Ranking: Lucene BM25, not raw FTS5 `bm25()`

```
IDF(t)   = ln(1 + (N - df + 0.5) / (df + 0.5))
score(t) = IDF(t) · tf·(k1 + 1) / (tf + k1·(1 - b + b·dl/avgdl))
k1 = 1.2, b = 0.75
```

The IDF is strictly positive. Raw SQLite FTS5 floors IDF at `1e-6`; on a five-note
folder where a term appears in all five files, raw scores print as
`-0.000`, which looks broken in a demo. The Lucene formulation keeps scores
positive and well separated: a single-file boundary case returns `0.4521`.

Boosts:

- **Phrase:** `0.5 × phrase_length × occurrences` for each quoted phrase.
- **Title:** `0.5 × Σ IDF(term)` for query terms present in the filename.
- `normalized_pct = 100 × score / top_score`.

Phrase queries are filtered positionally by FTS5, so `"search engine"` never
returns a note that merely contains both words somewhere.

## Query syntax

| Query | Meaning |
| --- | --- |
| `search engine` | any term may match; BM25 ranking decides |
| `"search engine"` | exact positional phrase |
| `-draft` | exclude notes containing `draft` |
| `"exact phrase" -old` | combination |
| empty / spaces | zero hits + friendly warning, never an error |
| `c++`, `foo-bar`, `NEAR("x"`, `AND OR NOT`, `title:hack`, `a*b:c`, unbalanced quotes | treated as literal text, zero `OperationalError` |

Every token is normalized and every FTS5 clause is double-quoted, with internal
quotes doubled. User text never reaches the `MATCH` parser raw. Exclusions are
applied in Python after retrieval.

## Environment variables

Two variables change where the engine looks without touching the command line:

| Variable | Used by | Default | What it does |
| --- | --- | --- | --- |
| `MINI_SEARCH_DB` | `mini-search` CLI, REST API | `.index/mini_search.db` | Path of the SQLite index database. |
| `MINI_SEARCH_FRONTEND` | REST API | bundled `frontend/` | Folder that holds an alternative web UI instead of the built-in one. |

Both are read at start-up, so set them before you run `mini-search` or start the server.

## Error handling

Each file is read inside its own guards; one bad file never aborts the scan.

| Reason | When |
| --- | --- |
| `empty_file` | 0 bytes, whitespace-only, no searchable words, or a document with no extractable text (e.g. a scanned PDF) |
| `binary_file` | NUL byte or >30% non-text control bytes after the BOM check, or an unreadable PDF/DOCX container |
| `permission_denied` | `[Errno 13]` while inspecting or opening |
| `unreadable_encoding` | a declared BOM could not be decoded |
| `file_too_large` | above the 10 MB limit |
| `broken_symlink` | link target is missing |
| `io_error` | any other `OSError`, directory race, or symlink resolving outside the indexed folder |

BOM checks run before the binary sniff. UTF-32 is tested before UTF-16
because `b"\xff\xfe"` is a prefix of the UTF-32-LE BOM, and valid UTF-16
notes contain NUL bytes in ASCII text and would be wrongly rejected by a naive
binary check.

All skips are persisted and shown in the UI's **folder health** drawer.

## REST API

| Method | Endpoint | Response |
| --- | --- | --- |
| GET | `/api/health` | `{"status":"ok","indexed":true}` |
| POST | `/api/index` | `IndexStats`; `400` for a missing/non-directory path |
| DELETE | `/api/index` | `{"deleted":true,"freed_bytes":N}`; removes the database and its WAL/SHM files |
| GET | `/api/stats` | `IndexStats` or `{"indexed":false}` |
| GET | `/api/search?q=&limit=20&offset=0` | `SearchResponse`; blank query = 200 + warning |
| GET | `/api/documents/{doc_id}` | `DocumentContent`; `404` when missing |
| POST | `/api/watcher` | `{"enabled":true}` → `{"watcher_active":true}`; `409` before indexing |
| GET | `/` and `/static/*` | the zero-build frontend |

All response bodies are the frozen Pydantic models in
[`src/search_engine/contracts.py`](src/search_engine/contracts.py). Interactive
docs are at `/docs`.

## CLI

```bash
mini-search index  <folder> [--db PATH] [--full]
mini-search search "search engine" [--limit N] [--db PATH]
mini-search serve  demo_notes --host 127.0.0.1 --port 8000 --watch
mini-search stats  [--db PATH]
```

The CLI uses the same engine and protocol as the web app. `serve` indexes the
folder on startup and `--watch` keeps it in sync.

## Project layout

```
src/search_engine/
  contracts.py      frozen Pydantic models + SearchServiceProtocol
  textproc.py       tokenizer, Porter stemmer, phrase positions
  ingestion.py      defensive folder reader + skip diagnostics
  extract.py        HTML, DOCX and PDF text extraction
  storage.py        SQLite WAL, FTS5, postings, incremental upsert/prune
  query_parser.py   safe query grammar and FTS5 clause builder
  ranking.py        explainable Lucene BM25 + boosts
  snippets.py       HTML-escaped multi-window <mark> snippets
  fuzzy.py          rapidfuzz "Did you mean?"
  watcher.py        debounced watchdog observer
  engine.py         MiniSearchEngine facade
  api.py            7 REST endpoints, the index reset + static frontend
  mock_engine.py    deterministic mock for API/UI development
  cli.py            index / search / serve / stats
frontend/           index.html, styles.css, app.js, desktop.js (no build step)
desktop/            native desktop wrapper, packaging and runtime self-test
scripts/            deterministic demo corpus generator
tests/              pytest suite: parser safety, IDF boundary, BOM, XSS, API, CLI, extraction
benchmarks/         indexing throughput + P50/P95 latency
docs/slides.md      Marp demo deck for the presentation
SPEC.md              frozen functional/technical specification
AGENTS.md            file-ownership matrix used during the parallel build
```

## Tests and measured performance

```bash
pytest -q
python benchmarks/bench_scale.py            # 500 and 2,000 synthetic notes
```

Measured in this workspace (Python 3.12.3, SQLite 3.45.1):

| files | index time | files/s | search P50 | search P95 | db size |
| ----: | ---------: | ------: | ---------: | ---------: | ------: |
| 500   | 3.07 s     | 162.9   | 82.19 ms   | 91.93 ms   | 9.55 MB |
| 2000  | 12.52 s    | 159.7   | 136.78 ms  | 145.96 ms  | 39.16 MB |

Search latency includes parsing, FTS5 candidate retrieval, BM25 rescoring and
snippet generation. The mixed query set deliberately includes broad queries
that match almost every note, so these are conservative numbers.

Test coverage highlights:

- Porter reference pairs and positional phrase counting
- adversarial query strings against real SQLite FTS5 (`c++`, `foo-bar`,
  `NEAR("x"`, operators, unbalanced quotes, punctuation-only)
- positive IDF on one-file and five-file corpora, tf saturation, length penalty
- UTF-16/UTF-32 BOM decoding, Latin-1 fallback, fake PNG, empty files,
  permission denial, broken symlinks, oversized files
- HTML, DOCX and PDF extraction, including encrypted PDFs and corrupt archives
- `<script>` escaping and "only `<mark>` tags are emitted"
- incremental re-index, pruning of deleted files and of files that become unreadable
- live watchdog re-indexing
- all seven REST endpoints, 400/404/409/501 paths, limit clamping, pagination
- CLI index/search/stats and the generated demo corpus end to end

## Design decisions and limits

- **Hybrid index.** FTS5 is the storage engine and candidate retriever; the
  postings table makes BM25 statistics visible and independent of FTS5's
  small-corpus IDF floor.
- **One active folder.** Re-indexing a different folder replaces the previous
  collection, which matches the "search my notes folder" use case.
- **Lexical matching only.** `car` will not find `automobile`; the clean next
  step is local embeddings + Reciprocal Rank Fusion (`k = 60`) over the same
  candidates, with BM25 kept for explainability.
- **Text extraction only.** PDF, Word, HTML and source code are converted to
  plain text before indexing. Images and scanned PDFs need OCR, which is not
  bundled; no web crawling.
- **In-memory BM25 statistics per query** are computed from SQLite; at personal
  note scale this stays well under 150 ms even at 2,000 files.

## Attribution

The project is MIT-licensed; see [`LICENSE`](LICENSE) and
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) for the desktop runtime.

- **SQLite FTS5** — public-domain extension bundled with CPython, used for
  persistence, Porter stemming, candidate retrieval and exact phrase matching.
- **BM25** — the Lucene `BM25Similarity` formulation (Apache-2.0), following the
  compact pattern of [`alexmolas/microsearch`](https://github.com/alexmolas/microsearch) (MIT).
- **Porter stemmer** — Martin Porter's public-domain 1980 algorithm,
  re-implemented in `textproc.py` for Python-side term statistics.
- **FastAPI** (MIT), **uvicorn** (BSD), **Pydantic** (MIT),
  **charset-normalizer** (MIT), **rapidfuzz** (MIT), **watchdog** (Apache-2.0),
  **pypdf** (BSD-3-Clause), **pytest** (MIT), **httpx** (BSD).

The application layers — reader, parser, ranking, snippets, storage schema,
engine, API, UI and demo corpus — are original code written for this project.

## Troubleshooting

- **FTS5 unavailable** — use the standard CPython build (it bundles SQLite with
  FTS5); some minimal Linux Python packages disable it.
- **Watcher unavailable** — `pip install watchdog`; without it, indexing and
  search still work, and the UI reports the watcher as off.
- **Port busy** — `mini-search serve demo_notes --port 8001`.
- **Fresh start** — delete `.index/` (or pass `--db /tmp/my.db`).
