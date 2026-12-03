#!/usr/bin/env python3
"""Generate a deterministic demo corpus for the Mini Search Engine.

The corpus contains 25 cohesive notes about local search plus 10 adversarial
cases: five files that a resilient reader must skip (and explain) and five
tricky-but-valid cases that must still be indexed correctly.

Re-running is safe: only files recorded in this generator's own manifest are
removed, so unrelated notes in the output folder are never touched.
"""

from __future__ import annotations

import argparse
import codecs
import json
import os
import sys
from pathlib import Path

MANIFEST_NAME = ".demo_corpus_manifest.json"

TOPICAL_NOTES: list[tuple[str, str]] = [
    (
        "01_inverted_index.md",
        """# Building the inverted index

An inverted index is the heart of any search engine. Instead of scanning every note on
every query, we tokenize each document once and store a postings list for every term. The
postings list records which document contains the term and how many times it appears. At
query time the search engine only visits the dictionary entry for the query terms and the
matching postings lists.

For our local notes folder the dictionary is small, so the whole index fits comfortably in
SQLite. The FTS5 virtual table stores the tokenized text and positions, while a separate
postings table keeps the term frequency values used by the BM25 scorer. Keeping both
structures derived from the same tokenizer means the candidate set and the ranking
statistics never disagree.

The index is persistent: restarting the server does not rebuild it. A SHA-256 hash per file
decides whether a note must be re-indexed, so an incremental scan only touches files that
actually changed.
""",
    ),
    (
        "02_bm25_ranking.md",
        """# BM25 ranking, intuitively

BM25 is a ranking function that balances three signals: how often a term appears in a
document (term frequency), how rare the term is across the corpus (inverse document
frequency), and how long the document is (length normalization).

Term frequency saturates. Finding "index" ten times instead of five does not double the
score; the k1 parameter caps the gain so keyword stuffing cannot dominate. IDF rewards rare
words: "tokenizer" is more informative than "the". The b parameter controls length
normalization so a long note does not win simply because it has more chances to mention a
term.

Our Lucene-style formula uses IDF = ln(1 + (N - df + 0.5) / (df + 0.5)), k1 = 1.2 and
b = 0.75. Unlike the raw SQLite FTS5 bm25() score, this IDF is strictly positive even when a
term appears in every file, which matters on a tiny grading folder.

Exact phrase matches and filename matches add explicit boosts on top of the BM25 score.
""",
    ),
    (
        "03_sqlite_fts5.md",
        """# SQLite FTS5 notes

FTS5 is a full-text search extension built into SQLite. A virtual table keeps the tokenized
text and a positional index, so MATCH can answer word queries and exact phrase queries
without a separate server. We declare the table with tokenize='porter unicode61
remove_diacritics 2', which lowercases text, applies Porter stemming and folds accents.

The raw bm25() function is useful for a quick sanity check but not for display. On small
folders its Robertson-Sparck-Jones IDF floors at 1e-6 and multiplies by -1, producing
scores like -0.000. We therefore use FTS5 only to retrieve candidates and verify phrases,
then rescore every candidate in Python.

Queries are never interpolated raw. Punctuation such as c++, foo-bar or an unbalanced quote
is parsed first and each clause is double-quoted, so the MATCH grammar never sees a bare
operator.

The database runs in WAL mode so the watcher can write while the API reads.
""",
    ),
    (
        "04_phrase_search.md",
        """# Exact phrase search

An exact phrase query asks for tokens that appear consecutively and in order, not merely
somewhere in the same note. Bag-of-words indexes cannot answer that; they lose token
positions. FTS5 keeps a positional index by default, so the query "search engine" is
verified as a phrase rather than as two independent words.

In the query language, wrapping text in double quotes enables this mode. The parser records
the phrase separately, the MATCH clause asks for the exact sequence, and only documents that
pass the positional check become candidates. The BM25 scorer then ranks those candidates by
the phrase terms and adds a phrase boost proportional to the phrase length and the number of
occurrences.

The demo corpus includes a dense note that repeats "search engine" many times in a short file
and a sparse note that mentions the phrase once inside a long essay. The dense note ranks
first, which is the result most people expect.

Phrase search is strict: a document with "search" in one paragraph and "engine" in another is
correctly excluded.
""",
    ),
    (
        "05_tokenization.md",
        """# Tokenization and stemming

Tokenization decides what counts as a word. We split on Unicode word boundaries, drop
underscores, lowercase everything and fold diacritics so café matches cafe. Hyphenated code
terms such as foo-bar become two tokens, which is why the query parser also quotes the
original text safely.

Stemming maps inflections to a shared root. Porter's algorithm turns running, runs and ran
into run, so a note about running a search does not disappear when the user searches for run.
The FTS5 table uses the built-in porter tokenizer, and the Python scorer applies the same
public-domain algorithm to keep term statistics consistent.

Stop words are deliberately not removed. In a small notes folder a word like "the" is cheap to
store, and removing it would break exact phrase queries. IDF already gives common words a low
weight.

The tokenizer is also the foundation of snippet highlighting: it records offsets so we can
wrap the matched span in a mark tag.
""",
    ),
    (
        "06_error_handling.md",
        """# Reading messy folders without crashing

A folder of notes is rarely tidy. There may be empty files, a screenshot renamed to .txt, a
note saved as UTF-16 by an old editor, a broken symlink and a file the current user cannot
open. The reader treats every file as suspect and captures failures per file instead of
aborting the scan.

The pipeline is ordered. Path checks catch broken symlinks and permission problems. A size
guard rejects files over ten megabytes and classifies zero-byte or whitespace-only notes as
empty. Binary detection inspects the first eight kilobytes: UTF-16 and UTF-32 byte order marks
are checked before NUL bytes, because valid UTF-16 ASCII text legitimately contains NUL bytes.
After that, strict UTF-8 decoding is tried, then charset-normalizer, then a latin-1 fallback.

Every skip is recorded with a machine-readable reason and shown in the folder health drawer.
The user sees exactly what was ignored and why, and one unreadable note never takes down the
index.
""",
    ),
    (
        "07_watcher.md",
        """# Watching the folder

The optional watchdog observer turns the search engine into a live index. When a note is
saved, the observer receives a filesystem event, waits for a short debounce window and then
triggers an incremental scan. Debouncing matters: editors often write a file several times in
a row, and indexing after every partial write would waste work.

On Linux the observer uses inotify, on macOS FSEvents and on Windows the native
read-directory-changes API. The watcher runs on its own thread. SQLite connections are opened
per operation and the database runs in WAL mode, so a scan does not block a search that is
already running.

A SHA-256 content hash is the final guard. Some filesystems emit metadata-only events, and a
save that did not change the text should not re-index the file. If the hash matches, the
document is counted as unchanged and the old index entry is kept.

The web UI exposes a watch toggle, and the CLI can start the same observer with the --watch
flag.
""",
    ),
    (
        "08_api_design.md",
        """# REST API design

The server is a small FastAPI application. It exposes seven endpoints: health, index, stats,
search, document content, watcher control and the static frontend. Request and response
bodies are Pydantic models frozen in contracts.py, so the frontend, the CLI and the tests all
agree on the same field names.

POST /api/index accepts a folder path and an incremental flag and returns index statistics.
A missing folder or a path that is not a directory produces a clean 400 rather than a stack
trace. GET /api/search accepts q, limit and offset; the limit is clamped and a blank query
returns zero hits with a friendly warning. GET /api/documents/{id} returns the full note or a
404.

The application object is built by a create_app(engine) factory. Production passes the real
search engine; the frontend branch can pass a deterministic mock with the same protocol,
which is how the UI was developed before the core engine landed.

Because the handlers are synchronous functions, FastAPI runs them in its thread pool, keeping
SQLite work off the event loop.
""",
    ),
    (
        "09_ui_notes.md",
        """# Designing the search page

The interface is deliberately one page. The folder path and the index button sit in the
header, the search box is the first thing the eye lands on, and results appear as cards
underneath. There is no build step and no framework: three static files are enough.

Each result card shows the rank, filename, relative path, a relevance bar and the raw BM25
score. Snippets highlight query matches with mark tags. A disclosure panel titled "Why this
ranked" exposes the per-term table: term frequency, document frequency, IDF, BM25
contribution, document length, average length, phrase boost and title boost. This makes the
ranking explainable during a live demo instead of a black box.

Keyboard shortcuts keep the flow fast. The slash key focuses the search field, Escape closes
the document modal or the skipped-files drawer. Search is debounced by 200 milliseconds so
typing does not flood the API.

The folder health badge is clickable. It opens a drawer that groups skipped files by reason,
which is the most direct way to show that error handling works.

Empty states matter too: before indexing, the page explains how to start; after a query with
no hits, it offers a did-you-mean suggestion.
""",
    ),
    (
        "10_ranking_experiments.md",
        """# Ranking experiments

We compared raw SQLite FTS5 scores with the Python Lucene-BM25 rescoring on the same tiny
folder. On five files where the word "search" appeared in all five, FTS5 produced
-0.0000019, -0.0000017 and -0.0000006. Rounded to three decimals every one of them displayed
as -0.000, which is useless in a demo.

The Lucene IDF formula gives a positive score even when document frequency equals the corpus
size. On a one-file folder with three occurrences of the query in a ten-token file, the score
is 0.4521. On a five-file folder with an average length of thirty tokens, a dense short note
scores about 0.173, a medium note about 0.142 and a long passing mention about 0.062.

We also measured the effect of the phrase boost. A two-word phrase occurring three times in a
short note gains 0.5 times two times three, which is enough to lift it above a longer note
that mentions both words separately. Title matches add a smaller boost of 0.5 times the summed
IDF.

The lesson: on small corpora, ranking needs a positive IDF and explicit boosts, not a raw
engine score.
""",
    ),
    (
        "11_query_operators.md",
        """# Query syntax

The search box accepts three constructs. Plain words are combined as alternatives and ranked
by BM25, so a note containing both words naturally outranks a note containing only one. Double
quotes request an exact phrase and are verified positionally. A leading minus excludes a term
or a quoted phrase.

Examples: search engine finds notes about either word. "search engine" requires the adjacent
phrase. ranking -draft hides drafts. "exact phrase" -old combines both. A blank query is not an
error; it returns zero hits with a hint.

Safety is part of the syntax. Characters that mean something to FTS5, such as plus, minus,
colon, asterisk and the keywords AND, OR, NOT and NEAR, are treated literally. The parser
quotes every clause and doubles internal quotes, so c++, foo-bar, an unbalanced NEAR( and
title:hack cannot raise an OperationalError.

Exclusions are applied after retrieval, in Python, using the same stemmed tokens as the index.
That keeps the FTS5 query simple and avoids operator precedence bugs.

The API echoes parsed_terms, parsed_phrases and excluded_terms so the UI can show how the
query was understood.
""",
    ),
    (
        "12_xss_safety.md",
        """# Snippets and XSS safety

Search results contain excerpts of user notes, and notes can contain anything. A programming
note might include the literal text <script>alert('xss')</script> or a C++ template such as
vector<int>. If the server injected raw note text into the page, the browser would execute the
script.

The rule is simple: escape first, then mark. The snippet generator extracts a plain-text
window, applies html.escape to every segment, and only then wraps matched spans in mark tags.
The only markup the frontend receives from the snippet field is mark and the closing tag.
Everything else is entity-encoded.

The frontend adds a second layer of defence. Filenames, paths, titles and the full document
body are inserted with textContent, never innerHTML. Only the pre-escaped snippets use
innerHTML, and the mark tags they contain are generated by our own code.

The demo corpus includes a note with a script tag and a vector template, so the behaviour is
easy to verify live. Opening that note in the modal shows the literal characters, and the
snippet highlight still works around the query terms.

Security is not a separate feature here; it is a property of the snippet pipeline.
""",
    ),
    (
        "13_performance.md",
        """# Performance notes

The engine is built for a personal notes folder, not a web-scale corpus, but the numbers are
still worth measuring. Indexing is dominated by file I/O and tokenization. On a warm disk, a
few hundred small notes are processed in well under a second, and two thousand notes in a few
seconds.

Search latency has three parts: parsing the query, fetching candidate ids from FTS5, and
scoring the candidates in Python. The candidate set is usually a small fraction of the corpus,
so scoring is cheap. The snippets are generated only for the page of results that is actually
returned, not for every match.

The benchmark script generates five hundred and two thousand synthetic notes, indexes each
folder and runs a repeated query mix. It reports index seconds, files per second, and P50 and
P95 search latency. We publish the measured table in the README rather than guessing.

SQLite runs in WAL mode and each operation opens its own connection, so the API thread pool
and the folder watcher can work concurrently without a global lock. The index is a single
database file that can be copied or deleted.

The design favours predictable latency and explainability over raw throughput.
""",
    ),
    (
        "14_stemming.md",
        """# Porter stemming in practice

The Porter stemmer is a classic 1980 algorithm. It removes plural and verbal suffixes in a
small number of rule steps, producing a stem that is not always a real word but is stable:
running and runs both become run, indexing becomes index, ranked becomes rank.

Consistency is more important than linguistic perfection. The FTS5 index uses its built-in
porter tokenizer, and the Python scorer applies a matching implementation. If the two
disagreed, a document could be retrieved as a candidate but receive a term frequency of zero
during scoring, which would look like a ranking bug.

Stemming improves recall. A search for algorithms also finds algorithm, algorithmic and
algorithmically, which matters when notes mix singular and plural forms. It can also be too
aggressive: universe and university share a stem under some rules, so rare false positives are
possible.

We keep the stem in the postings table and show the original query terms in the interface. The
score breakdown lists the term the user typed, so the explanation stays readable.
""",
    ),
    (
        "15_fuzzy_matching.md",
        """# Did you mean?

Typos are common, especially during a live demo. The fuzzy matcher takes a query term that
produced no hits, compares it with the indexed vocabulary using rapidfuzz, and offers the
closest term above a similarity cutoff. A misspelled version of algorithm suggests algorithm;
a misspelled version of stemming suggests stemming.

The vocabulary comes from the postings table, so it reflects the actual notes rather than a
fixed dictionary. The matcher runs only when a search returns zero results, which keeps the
normal path fast. A suggestion is a string in the response, and the UI renders it as a
clickable banner.

Rapidfuzz uses an optimized edit-distance implementation and returns a score between zero and
one hundred. We require a score of at least seventy and prefer the highest-scoring candidate,
breaking ties alphabetically for determinism.

Fuzzy matching is not a replacement for stemming. Stemming handles morphology; fuzzy matching
handles mistakes. Together they cover the two most common reasons a user sees an empty result
page.

The demo corpus deliberately contains algorithm in several notes so the suggestion is easy to
trigger.
""",
    ),
    (
        "16_testing_plan.md",
        """# Testing plan

The test suite is organized around risks rather than modules. Parser tests feed adversarial
strings such as empty input, spaces, c++, foo-bar, an unbalanced NEAR(, quotes, AND OR NOT and
column filters, then assert that the generated FTS5 query executes without an
OperationalError. Ranking tests pin the documented boundary case to 0.4521 and verify that a
dense short note outranks a long passing mention.

Ingestion tests build a temporary folder containing an empty file, a whitespace-only file, a
fake PNG named .txt, a UTF-16 note with a BOM, a Latin-1 note and a broken symlink. They assert
the exact skip reasons and that the UTF-16 note is indexed rather than rejected. Permission
tests are skipped when the process runs as root.

Snippet tests check that a script tag is escaped and that only mark tags survive. API tests use
FastAPI's TestClient with a temporary engine and cover all seven endpoints, including 400 for a
missing folder and 404 for an unknown document id.

An integration test indexes the generated demo corpus and runs real queries: a phrase, a typo,
an exclusion and a punctuation-only string.
""",
    ),
    (
        "17_sqlite_pragmas.md",
        """# SQLite schema and pragmas

The index lives in one SQLite file. We enable WAL mode so readers and the watcher writer do
not block each other, set synchronous to NORMAL for a good durability and speed balance, and
enable foreign keys for cleanliness even though the schema is simple.

The documents table stores the canonical metadata: absolute path, relative path, filename,
content, SHA-256 hash, modification time, size, encoding, token count and indexing timestamp.
A unique index on path makes upserts cheap. The FTS5 virtual table stores filename and body
and uses its rowid to point back at the document id. The postings table stores term, document
id and term frequency with a composite primary key.

An index operation is one transaction. Old postings and the old FTS row are deleted, the
document row is inserted, and the new postings and FTS row are written. If anything fails, the
transaction rolls back and the previous index state survives. Deleted files are pruned in the
same transaction.

The metadata table keeps the last index statistics as JSON so the stats endpoint can answer
after a restart without rescanning the folder.
""",
    ),
    (
        "18_snippet_windows.md",
        """# Snippet windows

A snippet is a short excerpt that shows why a document matched. Showing the first 160
characters of every file is easy but unhelpful when the match is at the end. We instead score
candidate windows by the number and weight of matches they contain.

The tokenizer produces tokens with character offsets. Query terms are stemmed and matched
against token stems, and phrase queries are matched against consecutive token sequences. Every
match becomes a character range with a weight: a phrase occurrence weighs more than a single
term. Windows of roughly 180 characters are scored by summing the weights inside them, and the
best window is chosen first.

A second window is chosen only if it does not overlap the first and still contains a match, so
a long note can show two separate contexts. When a window does not start at the beginning of
the file, an ellipsis marks the cut. Cuts are moved to the nearest whitespace so words are not
sliced in half.

The window is escaped as HTML before mark tags are inserted, which is what keeps notes
containing angle brackets safe.
""",
    ),
    (
        "19_cli_usage.md",
        """# Command line usage

The CLI wraps the same engine as the web server. Four commands cover the workflow. The index
command scans a folder and prints counts for indexed, unchanged, removed, skipped and total
tokens, followed by the skipped files grouped by reason. The search command prints a ranked
list with score, normalized percentage, path and highlighted snippets. The stats command
prints the current index summary. The serve command starts the FastAPI server and optionally
indexes a folder first.

A typical session: generate the demo corpus, run the index command on it, search for "search
engine", then start the server and open the browser. The database path defaults to
.index/mini_search.db and can be overridden with --db, so tests and experiments can use a
temporary index.

The search command accepts word queries, quoted phrases and exclusions, exactly like the web
box. Output is colored when the terminal supports it and plain when it does not; NO_COLOR is
respected. The exit code is zero for a successful search even when there are no hits, and
non-zero for an invalid folder or a missing index.
""",
    ),
    (
        "20_demo_script.md",
        """# Three-minute demo script

First, index the messy folder. Point at the timing, then open the folder health drawer and
show the five skipped files: empty, whitespace-only, fake image, unreadable and broken
symlink. The point is that nothing crashed and every decision is visible.

Second, search for search engine as plain words, then as a quoted phrase. Show the highlighted
snippets and open a note in the modal. The dense note should rank first; expand "Why this
ranked" and read the term frequency, IDF and phrase boost out loud.

Third, run the punctuation torture test. Enter c++, foo-bar, an unbalanced NEAR( and an empty
query. Every one returns a normal response. Then type a misspelled algorithm and click the
did-you-mean suggestion.

Fourth, prove the watcher. Create a new note in a terminal, wait about two seconds, and search
for a unique phrase from it. The result appears without pressing re-index.

Finally, state the limitation and the extension: lexical BM25 cannot match unseen synonyms,
and the next step is hybrid retrieval with local embeddings fused by reciprocal rank fusion.
Keep a screen recording as backup.
""",
    ),
    (
        "21_limitations.md",
        """# Limitations and next steps

This is a lexical search engine. It matches tokens and stems, not meaning. Searching for car
will not find a note that only says automobile, and a query phrased as a question may match
many words that are individually common. Synonyms, translations and paraphrases are outside
the current scope.

The corpus is a folder of plain text notes. PDF, Word documents and images are not extracted;
they are skipped or read as binary. Ranking is tuned for small personal corpora, and the index
is a local SQLite file rather than a distributed service.

The natural extension is hybrid retrieval. Encode each note with a small local embedding
model, store the vectors next to the postings, and retrieve a semantic candidate list in
parallel with the lexical one. Fuse the two rankings with reciprocal rank fusion,
score = sum of 1 / (60 + rank), which is robust without score calibration. Re-rank the fused
top fifty with the existing BM25 evidence for explainability.

Other next steps: field boosts for headings, saved searches, an index over multiple folders,
and a synonym file that expands query terms before retrieval.

The current design remains a strong baseline: fast, deterministic, dependency-light and fully
explainable.
""",
    ),
    (
        "22_project_plan.md",
        """# Twenty-hour build plan

Stage zero freezes the contracts: Pydantic models, the service protocol, the REST
specification, the file ownership matrix and explicit non-goals. Freezing first prevents three
parallel workers from inventing incompatible field names.

Stage one builds the core in two slices. The ingestion and storage slice produces a persistent
FTS5 index and the postings table. The query and ranking slice adds the parser, the Lucene BM25
scorer, snippets and the engine facade. In parallel the API branch builds the seven endpoints
against a mock engine and the QA branch generates the messy corpus and the first tests.

Stage two adds differentiation: incremental re-indexing, the debounced watcher, fuzzy
suggestions, the score breakdown panel, the skipped-files drawer and the benchmark script.

Merge gates run the linter, the type checker and the full test suite after each branch lands.
The final stage is a feature freeze, a clean-room install, a README with measured numbers and a
rehearsed three-minute demo.

The rubric rewards a working prototype and a clear explanation more than feature count, so
every stage keeps the demo path working.
""",
    ),
    (
        "23_glossary.md",
        """# Glossary

Term frequency (tf): the number of times a stemmed query term occurs in a document. Document
frequency (df): the number of documents that contain the term. Inverse document frequency
(IDF): a weight that is high for rare terms and low for common ones. In the Lucene formula it
is ln(1 + (N - df + 0.5) / (df + 0.5)), which stays positive even when df equals N.

Postings list: the list of documents and frequencies associated with one term. Inverted index:
the dictionary of terms mapped to their postings lists. Tokenizer: the component that turns
text into normalized tokens. Stemmer: the component that reduces inflections to a shared root.
Stop words: very common words that some engines remove; this project keeps them.

BM25: the ranking function that combines tf saturation, IDF and length normalization. k1
controls saturation, b controls length normalization. Phrase query: a query that requires
consecutive tokens in order. Snippet: a short highlighted excerpt. Reciprocal rank fusion: a
method for merging ranked lists using 1 / (k + rank).

WAL: SQLite's write-ahead logging mode, which allows concurrent readers and one writer.
Debounce: waiting for a quiet period before reacting to filesystem events.
""",
    ),
    (
        "24_meeting_notes.md",
        """# Team meeting notes

We agreed that the demo must run offline. No CDN fonts, no external JavaScript, no network
calls at runtime. The frontend is three static files served by the same FastAPI process as the
API.

Open question: should the index button replace the whole index or update it incrementally?
Decision: incremental by default, with a full rebuild option in the CLI. A file whose SHA-256
hash did not change is counted as unchanged and skipped.

We reviewed the skipped-files experience. The badge must be visible without scrolling and must
open a drawer that explains each reason in plain language, not just a code. The evaluator
should be able to see error handling working in one click.

Ranking was reviewed on the five-file test folder. Raw FTS5 scores were negative and rounded
to -0.000, so the Python BM25 rescoring is mandatory. The phrase boost and title boost need to
be visible in the explanation panel.

Action items: finish the corpus generator, measure index and search latency on five hundred
and two thousand files, write the README with real numbers, and rehearse the three-minute demo
twice. The feature freeze is at hour eighteen and a half.

Next meeting: review the benchmark table and the slide deck.
""",
    ),
    (
        "25_reading_list.md",
        """# Reading list

The SQLite FTS5 documentation is the primary reference for virtual tables, tokenizers, the
MATCH grammar, snippet() and the bm25() ranking function. Read the sections on the porter
tokenizer and on external content tables before changing the schema.

The Lucene BM25Similarity source and its Javadoc explain the exact IDF and saturation formulas
used here. The microsearch project by alexmolas is a compact reference for a small FastAPI
search service; its BM25 module is about eighty lines and easy to follow.

For evaluation, the BEIR benchmark papers describe why lexical baselines remain surprisingly
strong and how hybrid retrieval is usually evaluated. The reciprocal rank fusion paper by
Cormack, Clarke and Buettcher gives the k = 60 constant that appears in most hybrid search
systems.

For Python tooling, the FastAPI tutorial covers dependency injection and TestClient, the
watchdog quickstart covers observers and event handlers, and the rapidfuzz documentation
covers process.extractOne and score cutoffs.

Finally, Martin Porter's original stemming paper and the public-domain reference
implementation are worth reading before touching the stemmer. Small changes there affect both
recall and the term statistics used by ranking.
""",
    ),
]

DENSE_NOTE = (
    "# Dense note\n\n"
    + ("search engine " * 12).strip()
    + "\n\nThis short note repeats the phrase search engine on purpose so the BM25 term "
    "frequency and the phrase boost have something to reward. A dense short note should "
    "outrank a long essay that mentions the phrase only once. Term frequency saturates, "
    "but a high count in a short document is still a strong relevance signal, and the "
    "phrase boost adds to it. The same words appear again: search engine.\n"
)

SPARSE_NOTE = """# A long note about organising a folder

Keeping a personal notes folder tidy is a habit more than a tool. I use one folder per project
and a short numeric prefix on filenames so the list sorts naturally. Every note starts with a
title, a date and a sentence that says why the note exists. When a note grows past a few
hundred words I split it into a main page and a detail page, and I link the two by filename.

The folder is backed up to a second disk every evening. Backups are cheap and losing a year of
notes is not. I also keep a plain-text export of anything that lives in a proprietary format,
because a text file will still open in twenty years.

Search is the part I care about most. Browsing a tree works for ten notes and fails for a
thousand. A good local search engine should let me type two words and see the right note in
the first three results, with a snippet that shows why it matched. It should also survive the
mess: empty files, old encodings, a stray screenshot, a broken symlink.

This note is deliberately long and contains the comparison phrase exactly once, near the
end, so it can act as the sparse example for ranking experiments.
"""

XSS_NOTE = """# Security test note

This note exists to prove that snippets and the document modal never execute HTML from a
note. The literal text below must be displayed as characters, not interpreted by the browser.

<script>alert('xss')</script>

A C++ template can also confuse naive highlighters: vector<int> and std::map<std::string, int>
are ordinary text in a note. An image tag with an event handler is another classic:
<img src=x onerror=alert(1)>.

None of these should run. The snippet generator escapes the text first and only then inserts
mark tags around the matched span. A search for search engine or for vector should still
produce a readable, highlighted excerpt. The modal uses textContent, so the full note body is
inert as well.

This is a security regression test disguised as a note.
"""

UTF16_NOTE = """# Encoding test: UTF-16

This note is saved as UTF-16 little endian with a byte order mark. A naive binary detector
that rejects any file containing a NUL byte would throw it away, because UTF-16 encodes ASCII
characters with a zero high byte. The reader checks for the UTF-16 and UTF-32 byte order marks
before it scans for NUL bytes, so this note is decoded and indexed correctly.

It also contains accented words such as café, crème brûlée and naïve so the decoder is exercised
beyond plain ASCII. A search for encoding, café or search engine should find this note, and
the snippet should display the accents without mojibake.

The lesson is simple: check the declared encoding first, then guess, and never assume that a
zero byte means binary.
"""

LATIN1_NOTE = """# Le carnet en français

Ce carnet est enregistré en latin-1, un encodage ancien mais encore courant dans les vieux
fichiers texte. Il contient des caractères accentués : café, crème, naïve, façade et déjà vu.
Un décodeur strict en UTF-8 échoue sur ces octets, donc le moteur de recherche essaie ensuite
une détection automatique puis un repli en latin-1.

Le contenu parle de notes, de dossiers et de recherche locale. Une recherche pour café ou pour
crème devrait retrouver ce fichier sans erreur, et l'aperçu doit afficher les accents
correctement. Le moteur de recherche ne doit jamais planter à cause d'un encodage inattendu.

If you search for search engine, this note should also match, because it mentions the term once
in this English sentence.
"""

NESTED_NOTE = """# Nested note

This note lives three directories below the corpus root, in nested/deep/subdir. The scanner
walks the folder recursively with symlink following disabled, so the depth does not matter and
a symlink loop cannot trap the scan.

Nested folders are a realistic way to organise notes: one folder per project, one subfolder
per month, one file per meeting. A search engine that only reads the top level would miss most
of the corpus. The relative path stored in the index keeps the result readable even when two
files share a filename.

This note mentions the search engine, the folder walker and the relative path on purpose, so
queries about recursion or about nested notes can be demonstrated. It is otherwise an ordinary
note.
"""


def _clean_previous(root: Path) -> int:
    """Remove only files listed in this generator's manifest. Returns count."""
    manifest = root / MANIFEST_NAME
    if not manifest.is_file():
        return 0
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0

    removed = 0
    parents: set[Path] = set()
    files = data.get("files", []) if isinstance(data, dict) else []
    for rel in files:
        if not isinstance(rel, str):
            continue
        rel_path = Path(rel)
        if rel_path.is_absolute() or ".." in rel_path.parts:
            continue
        target = root / rel_path
        parents.add(target.parent)
        try:
            if target.is_symlink() or target.exists():
                target.unlink()
                removed += 1
        except OSError as exc:
            print(f"  warning: could not remove {target}: {exc}", file=sys.stderr)

    try:
        manifest.unlink()
    except OSError:
        pass

    for parent in sorted(parents, key=lambda p: len(p.parts), reverse=True):
        try:
            parent.rmdir()  # only succeeds when empty
        except OSError:
            pass
    return removed


class CorpusWriter:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files: list[str] = []

    def add_bytes(self, relative: str, data: bytes) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        self.files.append(relative)
        return path

    def add_text(self, relative: str, text: str, encoding: str = "utf-8") -> Path:
        return self.add_bytes(relative, text.encode(encoding))


def generate(root: Path) -> dict[str, int]:
    root.mkdir(parents=True, exist_ok=True)
    removed = _clean_previous(root)
    writer = CorpusWriter(root)

    for name, body in TOPICAL_NOTES:
        writer.add_text(name, body.rstrip() + "\n")

    # ---- tricky but valid -------------------------------------------------
    tricky_valid = 0

    writer.add_text("dense_note.txt", DENSE_NOTE)
    tricky_valid += 1
    writer.add_text("sparse_note.txt", SPARSE_NOTE)
    tricky_valid += 1

    writer.add_bytes(
        "utf16_note.txt",
        codecs.BOM_UTF16_LE + UTF16_NOTE.encode("utf-16-le"),
    )
    tricky_valid += 1

    writer.add_bytes("latin1_cafe.txt", LATIN1_NOTE.encode("latin-1"))
    tricky_valid += 1

    writer.add_text("nested/deep/subdir/nested_note.txt", NESTED_NOTE)
    tricky_valid += 1

    writer.add_text("xss_note.txt", XSS_NOTE)
    tricky_valid += 1

    # ---- files the reader must skip and explain ---------------------------
    skipped = 0

    writer.add_bytes("empty.txt", b"")
    skipped += 1

    writer.add_bytes("whitespace.txt", b"   \n\t\n  \n\n \t \n")
    skipped += 1

    fake_png = (
        b"\x89PNG\r\n\x1a\n"
        b"\x00\x00\x00\rIHDR"
        b"\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
        b"\x1f\x15\xc4\x89"
        b"\x00\x00\x00\x00IEND\xaeB`\x82"
        b"this is not really a text note\n"
    )
    writer.add_bytes("fake_image.txt", fake_png)
    skipped += 1

    unreadable = writer.add_text(
        "unreadable.txt",
        "# Unreadable test\n\nThis file is chmod 000 so the reader must report a "
        "permission error instead of crashing the scan.\n",
    )
    try:
        unreadable.chmod(0o000)
        skipped += 1
    except OSError as exc:  # pragma: no cover - platform dependent
        print(f"  warning: could not chmod {unreadable}: {exc}", file=sys.stderr)

    broken = root / "broken_link.txt"
    try:
        if broken.is_symlink() or broken.exists():
            broken.unlink()
        os.symlink("missing_target_that_does_not_exist.md", broken)
        writer.files.append("broken_link.txt")
        skipped += 1
    except (OSError, NotImplementedError) as exc:  # pragma: no cover - platform dependent
        print(f"  warning: could not create symlink {broken}: {exc}", file=sys.stderr)

    manifest = {
        "generator": "scripts/generate_demo_corpus.py",
        "files": writer.files,
    }
    (root / MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )

    return {
        "topical": len(TOPICAL_NOTES),
        "tricky_valid": tricky_valid,
        "skipped": skipped,
        "total_files": len(writer.files),
        "removed": removed,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="generate_demo_corpus.py",
        description=(
            "Generate the deterministic messy demo corpus for the Mini Search Engine. "
            "Re-running removes only files created by this script."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  python scripts/generate_demo_corpus.py\n"
            "  python scripts/generate_demo_corpus.py --output /tmp/demo_notes\n"
        ),
    )
    parser.add_argument(
        "--output",
        default="demo_notes",
        help="target folder (default: demo_notes)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.output).expanduser()
    if root.exists() and not root.is_dir():
        print(f"error: {root} exists and is not a directory", file=sys.stderr)
        return 2

    summary = generate(root)
    indexable = summary["topical"] + summary["tricky_valid"]

    print(f"Generated demo corpus in {root.resolve()}")
    print(f"  {summary['topical']:>2} topical notes")
    print(f"  {summary['tricky_valid']:>2} tricky-but-valid files (UTF-16, Latin-1, nested, XSS, ranking pair)")
    print(f"  {summary['skipped']:>2} files designed to be skipped and explained")
    print(f"  {summary['total_files']:>2} files total ({indexable} indexable, {summary['skipped']} skipped)")
    if summary["removed"]:
        print(f"  removed {summary['removed']} files from the previous generation")
    print()
    print("Next:")
    print(f"  mini-search index {root}")
    print(f"  mini-search search '\"search engine\"'")
    print(f"  mini-search serve {root} --watch")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
