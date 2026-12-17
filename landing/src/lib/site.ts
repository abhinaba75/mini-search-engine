export const REPO = "https://github.com/abhinaba75/mini-search-engine";
export const RELEASES = `${REPO}/releases`;
export const LATEST = `${REPO}/releases/tag/v1.1.5`;
export const VERSION = "v1.1.5";

const ASSET = `${REPO}/releases/download/v1.1.5`;

export type Platform = {
  id: string;
  name: string;
  arch: string;
  runtime: string;
  file: string;
  href: string;
  note: string;
  alt?: { label: string; href: string };
};

export const PLATFORMS: Platform[] = [
  {
    id: "macos",
    name: "macOS",
    arch: "Apple silicon · arm64",
    runtime: "macOS 13 or newer",
    file: "MiniSearch-macos-arm64.dmg",
    href: `${ASSET}/MiniSearch-macos-arm64.dmg`,
    note: "Unsigned: right-click, then Open the first time.",
    alt: { label: "Intel x86_64 build", href: `${ASSET}/MiniSearch-macos-x86_64.dmg` },
  },
  {
    id: "windows",
    name: "Windows",
    arch: "x64 · portable",
    runtime: "Windows 10 or 11, WebView2",
    file: "MiniSearch-windows-amd64.zip",
    href: `${ASSET}/MiniSearch-windows-amd64.zip`,
    note: "Unzip anywhere. No administrator install.",
  },
  {
    id: "linux",
    name: "Linux",
    arch: "x86_64 · portable",
    runtime: "Ubuntu 22.04 / 24.04",
    file: "MiniSearch-linux-x86_64.zip",
    href: `${ASSET}/MiniSearch-linux-x86_64.zip`,
    note: "Bundles Qt WebEngine, so no system WebKit needed.",
  },
];

export const SAMPLE_CORPUS = {
  label: "Sample notes corpus",
  href: `${ASSET}/MiniSearch-demo-notes.zip`,
};

export const CHECKSUMS = `${ASSET}/SHA256SUMS.txt`;

export const STATS = [
  { value: "0", label: "network requests at runtime" },
  { value: "220", label: "tests in the suite" },
  { value: "82 ms", label: "P50 search at 500 notes" },
  { value: "1", label: "SQLite file is the index" },
];

export const FORMAT_GROUPS = [
  {
    label: "Notes",
    extensions: ["txt", "md", "markdown", "text", "rst", "log", "org", "csv", "tsv"],
  },
  { label: "Web", extensions: ["html", "htm", "xhtml"] },
  { label: "Office", extensions: ["docx"] },
  { label: "PDF", extensions: ["pdf"] },
  {
    label: "Code",
    extensions: ["py", "js", "ts", "tsx", "jsx", "go", "rs", "java", "c", "cpp", "cs", "rb", "php", "swift", "sql", "sh", "json", "yaml", "toml", "xml", "css"],
  },
];

export const SKIP_REASONS = [
  { code: "empty_file", detail: "Zero bytes, whitespace only, or no extractable text." },
  { code: "binary_file", detail: "A NUL byte or mostly control bytes after the BOM check." },
  { code: "permission_denied", detail: "The operating system refused the open." },
  { code: "unreadable_encoding", detail: "A byte order mark that no fallback could decode." },
  { code: "file_too_large", detail: "Larger than the 10 MB limit." },
  { code: "broken_symlink", detail: "The link target no longer exists." },
  { code: "io_error", detail: "Any other read error or a folder changing mid-scan." },
];

export const FAQS = [
  {
    q: "Does anything leave my machine?",
    a: "No. The desktop app talks to a loopback-only server on 127.0.0.1 and makes zero network requests at runtime. There is no account, no telemetry, no analytics and no model download. The engine reads files, writes one SQLite index, and answers.",
  },
  {
    q: "Does it understand what I meant, or only what I typed?",
    a: "Only what you typed, and that is deliberate. Matching is lexical: BM25 over stemmed terms. A search for car will not find automobile, and an exact phrase needs the words in that order. Semantic search is the documented next step, not a hidden switch.",
  },
  {
    q: "What happens when I make a typo?",
    a: "The engine suggests a corrected query from the indexed vocabulary and labels it Did you mean? in the UI, CLI and API. The suggestion keeps quoted phrases, -exclusions, clause order, and the spelling and accents of words the index already knows. Your original query still runs, and gibberish below the similarity cutoff gets no suggestion.",
  },
  {
    q: "Can it index PDFs, Word files and source code?",
    a: "Yes. HTML has its tags and scripts stripped, DOCX text is read from word/document.xml with tabs and line breaks kept as word separators, PDF text comes from pypdf, and source code is read verbatim. Password-protected PDFs are skipped with a clear message. Images and scanned PDFs contain no extractable text and are reported as skipped rather than OCR'd.",
  },
  {
    q: "Where does the index live?",
    a: "In .index/mini_search.db beside the folder you indexed when you run the CLI or browser mode. The desktop app keeps it in your platform's per-user application data directory. Set MINI_SEARCH_DB to choose another path for the CLI or API. Click Delete database in the Library sidebar, delete the file manually, or pass --db to start a clean index; your notes are never modified. If the database is corrupt, CLI commands report a clear error and exit with status 1 instead of a traceback.",
  },
  {
    q: "Does the watcher wake itself up?",
    a: "No. It ignores the active database plus its WAL, SHM and journal sidecars, hidden files and folders below the watched root, and cache or dependency folders such as node_modules and __pycache__. A watched folder can still live inside a hidden parent such as ~/.notes; only hidden folders inside the root are ignored. New, moved and deleted subdirectories trigger the same debounced re-index as file changes.",
  },
  {
    q: "What happens with a messy folder?",
    a: "Each file is read inside its own guards, so one bad file never aborts a scan. UTF-16 and UTF-32 byte order marks are detected before the binary check, encodings fall back in order, and every skip is recorded with one of seven reasons and shown in the Folder Health view.",
  },
  {
    q: "Can I use it from a script?",
    a: "Yes. The CLI and REST API share the same engine, and both read MINI_SEARCH_DB to choose the index file. The API also reads MINI_SEARCH_FRONTEND to serve an alternative web UI. The README lists every endpoint, including DELETE /api/index to remove the database and its sidecars, and interactive API docs are at /docs.",
  },
  {
    q: "How large can the folder get?",
    a: "The published benchmark indexes 2,000 synthetic notes in 12.5 seconds at 39 MB, with a 137 ms P50 search. One folder is active at a time; re-indexing a different folder replaces the collection. Above personal-note scale, a vector store and different storage would be the right redesign.",
  },
  {
    q: "Which Python versions are tested?",
    a: "Python 3.10 or newer. CI runs the test suite on Python 3.10, 3.11 and 3.12 for every push to main and every pull request. The suite has 220 tests.",
  },
  {
    q: "Is it really open source?",
    a: "MIT licensed, with the engine, UI, tests, desktop shell and packaging recipes in one repository. Third-party runtime licenses are listed in THIRD_PARTY_NOTICES.md, and every release ships SHA256SUMS.txt because the binaries are unsigned.",
  },
];

export const PIPELINE = [
  { step: "01", title: "Scan", detail: "Recursive walk with symlink, size and permission guards." },
  { step: "02", title: "Read", detail: "BOM detection, binary sniff, encoding cascade, text extraction." },
  { step: "03", title: "Index", detail: "SQLite WAL, FTS5 porter unicode61, postings with real tf." },
  { step: "04", title: "Parse", detail: "Words, quoted phrases and exclusions, never raw MATCH input." },
  { step: "05", title: "Rank", detail: "Lucene BM25, phrase and filename boosts, positive IDF." },
  { step: "06", title: "Show", detail: "Escaped multi-window snippets and per-term evidence." },
];

export const TERMINAL_LINES = [
  { text: "mini-search serve demo_notes --watch", kind: "cmd" as const },
  { text: "", kind: "gap" as const },
  { text: "Indexed /Users/you/notes/demo_notes", kind: "ok" as const },
  { text: "  scanned 36 · indexed 31 · skipped 5 · 5,478 tokens", kind: "dim" as const },
  { text: "  Uvicorn running on http://127.0.0.1:8000", kind: "dim" as const },
  { text: "", kind: "gap" as const },
  { text: "GET /api/search?q=ranking -draft", kind: "cmd" as const },
  { text: "  4 hits · 1.8 ms · top score 8.42", kind: "ok" as const },
  { text: "", kind: "gap" as const },
  { text: "Watching for changes · debounce 0.60 s", kind: "amber" as const },
];
