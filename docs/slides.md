---
marp: true
theme: default
paginate: true
title: Mini Search Engine
description: A local, explainable search engine over a folder of notes and documents
---

# Mini Search Engine

**A local, explainable search engine over a folder of notes and documents**

SQLite FTS5 + Lucene BM25 · FastAPI · zero-build web UI · Python 3.10+

<!-- 3-minute live demo + viva deck -->

---

## 1. Problem & rubric coverage

- **Input:** a folder of messy notes and documents; words, `"exact phrases"`, `-exclude`
- **Output:** ranked results with 0–100% relevance, positive BM25 scores, highlighted previews
- **Error handling:** empty, binary, bad-encoding, permission-denied, symlink and malformed-query cases never crash
- **UI:** one command, one page, instant search, score explainer, skipped-files drawer
- **Demo:** every ranking decision is inspectable; every skipped file has a visible reason

> Built on SQLite FTS5 (public domain) + the Lucene BM25 formula, with the engine, reader, parser, snippet and UI layers written here.

---

## 2. System architecture

```
notes folder
    │
    ▼
ingestion.py ── BOM → binary → encoding waterfall ──► skipped_files
    │
    ▼
storage.py ── SQLite WAL: documents · postings · docs_fts (FTS5 porter)
    │
query ──► query_parser.py ──► safe FTS5 MATCH ──► candidates
                                                    │
                    ranking.py (Lucene BM25 + boosts)
                    snippets.py (escaped <mark> windows)
                    fuzzy.py (rapidfuzz did-you-mean)
                                                    │
                              engine.py (SearchServiceProtocol)
                                   │                    │
                              api.py (FastAPI)      cli.py
                                   │
                              frontend/ (HTML/CSS/JS)
```

No daemon, no Docker, no external database, no build step.

---

## 3. Hybrid BM25 ranking

```
IDF(t)   = ln(1 + (N - df + 0.5) / (df + 0.5))          ← always positive
score(t) = IDF(t) · tf·(k1+1) / (tf + k1·(1 - b + b·dl/avgdl))
k1 = 1.2, b = 0.75
```

- **FTS5 finds candidates and verifies exact phrases positionally**
- **Python rescores every candidate** with Lucene IDF, tf saturation and length normalization
- **Phrase boost** `0.5 × phrase_length × occurrences`; **title boost** `0.5 × Σ IDF`
- Explainable per hit: tf, df, IDF, BM25 contribution, doc length, avg length, boosts

### Why not display raw FTS5 `bm25()`?

On a 5-file folder where the term appears in 5 files, raw scores were
`-0.0000019 / -0.0000017 / -0.0000006` → every hit displays **-0.000**.
Lucene IDF stays positive: `N=1, df=1, tf=3, dl=10` → **0.4521**.

---

## 4. Error handling & edge-case defense

**Reader waterfall (per file, never aborts a scan)**

1. Path & symlink hygiene — broken symlink, permission denied, I/O error
2. Size guard — > 10 MB skipped; 0-byte / whitespace-only → `empty_file`
3. **BOM check before NUL check** — UTF-32/UTF-8/UTF-16 → binary sniff (control-byte ratio)
4. Encoding cascade — `utf-8-sig` → charset-normalizer → latin-1
5. Every skip persisted as `{reason, detail}` and shown in the folder-health drawer

**Query crash guard**

- Every clause is quoted; internal quotes doubled; raw text never reaches `MATCH`
- `c++`, `foo-bar`, `NEAR("x"`, unbalanced quotes, `AND OR NOT`, `title:hack` → literal, zero `OperationalError`
- Exclusions (`-draft`) applied in Python after retrieval

**XSS guard:** escape text first, then insert `<mark>`; modal uses `textContent`.

---

## 5. Measured performance & tests

Measured in the build workspace: Python 3.12.3, SQLite 3.45.1.

| files | index s | files/s | P50 ms | P95 ms | avg hits | db MB |
| ----: | ------: | ------: | -----: | -----: | -------: | ----: |
| 500   | 3.07    | 162.9   | 82.19  | 91.93  | 399.8    | 9.55  |
| 2000  | 12.52   | 159.7   | 136.78 | 145.96 | 1599.9   | 39.16 |

- **Test suite covers**: parser safety, positive-IDF boundary, UTF-16/BOM, binary disguise, permission denial, XSS escaping, HTML/DOCX/PDF extraction, incremental pruning, watcher, API contracts, CLI and the end-to-end demo corpus
- The query mix deliberately includes broad near-match-all queries, so P50/P95 are conservative
- Reproduce: `python benchmarks/bench_scale.py` · `pytest -q`

---

## 6. Live demo roadmap (3 minutes)

1. **Index the messy folder** — show timing, open the folder-health drawer: 5 skipped files, 5 reasons, zero crashes
2. **Word vs exact phrase** — `search engine` then `"search engine"`; dense note wins, snippets highlighted, modal opens
3. **Explain the ranking** — expand "Why this ranked": tf, df, IDF, length normalization, phrase boost
4. **Torture test** — `c++`, `foo-bar`, `NEAR("x"`, blank query → normal responses; misspelled `algoritm` → did-you-mean `algorithm`
5. **Live watcher** — save a new note, wait ~2 s, search a unique phrase; it appears without re-indexing

Backup: 90-second screen recording of the same sequence.

---

## 7. Limitations & next steps

**Honest limits**

- Lexical matching cannot bridge unseen synonyms: `car` ≠ `automobile`
- Notes, HTML, Word (`.docx`), PDFs and source code are indexed; images and scanned PDFs need OCR, which is not bundled
- Ranking tuned for small personal corpora; single-node SQLite index

**Next steps**

- Hybrid retrieval: small local embedding model + FTS5 candidates
- Fuse rankings with **Reciprocal Rank Fusion**, `score = Σ 1/(60 + rank)`
- Re-rank the fused top 50 with the existing BM25 evidence for explainability
- Field boosts for headings, synonyms file, multi-folder index

**Kept:** deterministic, offline, dependency-light and fully inspectable.
