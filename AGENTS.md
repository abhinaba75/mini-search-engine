# AGENTS.md — frozen file ownership

Three branches work in parallel in one repository. **Never edit a file you do
not own.** The contract (`SPEC.md`, `contracts.py`) is frozen; if it is wrong,
report it instead of silently diverging.

## Stage 0 — frozen, read-only for everyone

- `SPEC.md`
- `AGENTS.md`
- `pyproject.toml`
- `.gitignore`
- `src/search_engine/contracts.py`
- `src/search_engine/__init__.py`

## Branch 1 — core engine (primary agent)

Owns only:

- `src/search_engine/textproc.py`
- `src/search_engine/ingestion.py`
- `src/search_engine/storage.py`
- `src/search_engine/query_parser.py`
- `src/search_engine/ranking.py`
- `src/search_engine/snippets.py`
- `src/search_engine/fuzzy.py`
- `src/search_engine/watcher.py`
- `src/search_engine/engine.py`

## Branch 2 — API & UI (subagent "API & UI")

Owns only:

- `src/search_engine/mock_engine.py`
- `src/search_engine/api.py`
- `frontend/index.html`
- `frontend/styles.css`
- `frontend/app.js`

Must implement the API against `SearchServiceProtocol` and work with
`MockSearchEngine` before the real engine lands. Do not touch core modules.

## Branch 3 — QA, CLI, corpus, docs (subagent "QA & CLI")

Owns only:

- `src/search_engine/cli.py`
- `scripts/generate_demo_corpus.py`
- `tests/` (all test files)
- `benchmarks/`
- `docs/slides.md`
- `README.md` (primary agent reviews before freeze)
- generated `demo_notes/` (git-ignored runtime artifact)

Do not touch core, API or frontend files. If a test exposes a core bug, report
the failing test and expected behavior; the core owner fixes it.

## Invariants every branch must preserve

1. Never pass raw user input to SQLite FTS5 `MATCH`; only quoted, escaped
   clauses produced by `query_parser.py`.
2. Never display raw FTS5 `bm25()` scores. Ranking is Lucene BM25 with positive
   IDF in `ranking.py`.
3. UTF-32/UTF-16 BOM detection happens before NUL-byte binary detection.
4. All snippet text is HTML-escaped before `<mark>` wrapping.
5. `contracts.py` models are the wire format. Do not add/rename fields.
6. No placeholder TODOs or truncated files. Every module is complete,
   type-annotated and runnable.
7. Tests must not require network access.

## Merge order

`core` → `api-ui` → `qa-eval`. Run `python -m pytest` after each merge and fix
contract friction on the primary branch, not in a sibling's files.
