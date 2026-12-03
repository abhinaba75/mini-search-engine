/**
 * A tiny, honest slice of MiniSearch for the landing page.
 *
 * The real engine uses SQLite FTS5 for candidate retrieval and Python for
 * scoring. This is the same Lucene BM25 formulation (k1 = 1.2, b = 0.75,
 * strictly positive IDF) over eight sample notes, scored in the browser with
 * no request. Highlighting is rendered as React text nodes, never raw HTML.
 */

export type Note = {
  id: string;
  title: string;
  path: string;
  kind: string;
  body: string;
};

export type IndexedNote = Note & {
  tokens: string[];
  tokenSet: Set<string>;
  titleTokens: Set<string>;
  lowerBody: string;
  wordCount: number;
};

export type ParsedQuery = {
  terms: string[];
  phrases: string[];
  excluded: string[];
};

export type TermContribution = {
  term: string;
  tf: number;
  df: number;
  idf: number;
  bm25: number;
};

export type Hit = {
  note: IndexedNote;
  score: number;
  percent: number;
  terms: TermContribution[];
  titleBoost: number;
  phraseBoost: number;
  matchCount: number;
};

export type SnippetPart = { text: string; hit: boolean };

export type SearchOutcome = {
  hits: Hit[];
  parsed: ParsedQuery;
  terms: string[];
  ms: number;
};

const K1 = 1.2;
const B = 0.75;

export const NOTES: Note[] = [
  {
    id: "ranking",
    title: "How BM25 actually ranks",
    path: "search/ranking.md",
    kind: "MD",
    body: "BM25 rewards a term that is rare in the corpus. For each query term it multiplies inverse document frequency by a saturated term frequency. The IDF formula is ln(1 + (N - df + 0.5) / (df + 0.5)). Term frequency saturates with k1 = 1.2 and b = 0.75 normalizes for document length. A ranking with positive IDF never rounds to negative zero. Exact phrase boosts and filename boosts are added after the term score.",
  },
  {
    id: "experiments",
    title: "A ranking experiment log",
    path: "search/experiments.md",
    kind: "MD",
    body: "The ranking changed when k1 moved from 1.2 to 1.6. Phrase boosts stayed honest. A short note still beat a long note that repeated the term. This experiment log records the query, the top result, the BM25 evidence and the order after each change. Ranking is a product decision, not a magic number.",
  },
  {
    id: "operators",
    title: "Notes on query operators",
    path: "search/operators.md",
    kind: "MD",
    body: "Use a quoted exact phrase to require token positions, or a minus prefix to exclude a term. A query such as ranking -draft keeps the result set focused. Stray punctuation is harmless: c++, foo-bar, unbalanced quotes and operators such as NEAR are treated as literal text. Every clause is quoted before it reaches SQLite FTS5.",
  },
  {
    id: "index",
    title: "Inside the inverted index",
    path: "engine/index.md",
    kind: "MD",
    body: "SQLite FTS5 stores the inverted index and token positions. A second postings table keeps term frequency by document so the Python ranker can calculate BM25 without asking FTS5 for a score. Candidate retrieval is fast; reranking stays explainable. The index is one .db file with WAL enabled, never a service to operate.",
  },
  {
    id: "health",
    title: "Folder health is a feature",
    path: "ingestion/folder-health.md",
    kind: "MD",
    body: "A notes folder is never tidy. Empty files, binary exports, permission errors and broken symlinks should not abort a scan. Each file is read inside its own guard and skipped with a visible reason. UTF-32 and UTF-16 byte order marks are checked before NUL bytes, because a valid UTF-16 note contains NUL bytes in plain ASCII. Folder health turns a bad file into a diagnostic instead of a crash.",
  },
  {
    id: "xss",
    title: "Escaping is not optional",
    path: "frontend/xss.md",
    kind: "MD",
    body: "Snippet text is HTML-escaped before mark tags are added. That keeps a note containing a literal script tag from becoming executable. XSS is a test in the suite, not a promise in a README. The UI only ever trusts the escaped snippet generated on the server; the full note is inserted with textContent.",
  },
  {
    id: "watcher",
    title: "The watcher, with a debounce",
    path: "engine/watcher.md",
    kind: "MD",
    body: "A watchdog observer notices file changes and waits for a quiet moment before reindexing. The debounce avoids ten scans for one save from an editor. If the watcher is unavailable, search still works and the UI reports it as off. Reindexing is incremental: unchanged notes keep their postings, deleted notes disappear, and folder health is refreshed.",
  },
  {
    id: "draft",
    title: "A draft I keep ignoring",
    path: "drafts/roadmap-draft.md",
    kind: "MD",
    body: "This draft roadmap mentions ranking, semantic search and a hundred future ideas. It is intentionally not polished. Excluding the word draft with ranking -draft is a small demonstration of query syntax. The actual shipped scope stays local and explainable.",
  },
];

export function tokenize(text: string): string[] {
  return String(text).toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [];
}

const unique = (items: string[]) => [...new Set(items.filter(Boolean))];

export const INDEX: IndexedNote[] = NOTES.map((note) => {
  const tokens = tokenize(`${note.title} ${note.path} ${note.body}`);
  return {
    ...note,
    tokens,
    tokenSet: new Set(tokens),
    titleTokens: new Set(tokenize(note.title)),
    lowerBody: note.body.toLowerCase(),
    wordCount: tokens.length,
  };
});

const N = INDEX.length;
const AVG_LENGTH = INDEX.reduce((sum, note) => sum + note.wordCount, 0) / N;

export function parseQuery(raw: string): ParsedQuery {
  const phrases: string[] = [];
  const remainder = raw.replace(/"([^"]*)"/g, (_match, phrase: string) => {
    const clean = phrase.trim().toLowerCase();
    if (clean) phrases.push(clean);
    return " ";
  });

  const terms: string[] = [];
  const excluded: string[] = [];

  remainder
    .split(/\s+/)
    .filter(Boolean)
    .forEach((chunk) => {
      const negated = chunk.startsWith("-") && chunk.length > 1;
      tokenize(negated ? chunk.slice(1) : chunk).forEach((token) => {
        (negated ? excluded : terms).push(token);
      });
    });

  return {
    phrases: unique(phrases),
    terms: unique(terms),
    excluded: unique(excluded),
  };
}

function countOccurrences(haystack: string, needle: string): number {
  if (!needle) return 0;
  let count = 0;
  let cursor = 0;
  while ((cursor = haystack.indexOf(needle, cursor)) !== -1) {
    count += 1;
    cursor += needle.length;
  }
  return count;
}

export function search(raw: string): SearchOutcome {
  const started = performance.now();
  const parsed = parseQuery(raw);
  const positiveTerms = unique([
    ...parsed.terms,
    ...parsed.phrases.flatMap((phrase) => tokenize(phrase)),
  ]);

  const hits: Hit[] = [];

  if (positiveTerms.length > 0) {
    const documentFrequency = new Map<string, number>();
    positiveTerms.forEach((term) => {
      documentFrequency.set(
        term,
        INDEX.reduce((count, note) => count + (note.tokenSet.has(term) ? 1 : 0), 0),
      );
    });

    const idf = new Map<string, number>();
    positiveTerms.forEach((term) => {
      const df = documentFrequency.get(term) ?? 0;
      idf.set(term, Math.log(1 + (N - df + 0.5) / (df + 0.5)));
    });

    INDEX.forEach((note) => {
      if (parsed.excluded.some((term) => note.tokenSet.has(term))) return;

      const phraseCounts = parsed.phrases.map((phrase) => ({
        phrase,
        count: countOccurrences(note.lowerBody, phrase),
        words: tokenize(phrase).length,
      }));
      if (phraseCounts.some((item) => item.count === 0)) return;

      const terms: TermContribution[] = positiveTerms
        .map((term) => {
          const tf = note.tokens.filter((token) => token === term).length;
          const df = documentFrequency.get(term) ?? 0;
          const weight = idf.get(term) ?? 0;
          const denominator =
            tf + K1 * (1 - B + B * (note.wordCount / Math.max(AVG_LENGTH, 1)));
          const bm25 = tf ? (weight * (tf * (K1 + 1))) / denominator : 0;
          return { term, tf, df, idf: weight, bm25 };
        })
        .filter((item) => item.tf > 0 || note.titleTokens.has(item.term));

      if (terms.length === 0) return;

      const termScore = terms.reduce((sum, item) => sum + item.bm25, 0);
      const titleBoost =
        0.5 *
        positiveTerms.reduce(
          (sum, term) => sum + (note.titleTokens.has(term) ? (idf.get(term) ?? 0) : 0),
          0,
        );
      const phraseBoost = phraseCounts.reduce(
        (sum, item) => sum + 0.5 * item.words * item.count,
        0,
      );
      const score = termScore + titleBoost + phraseBoost;
      if (score <= 0) return;

      hits.push({
        note,
        score,
        percent: 100,
        terms,
        titleBoost,
        phraseBoost,
        matchCount:
          terms.reduce((sum, item) => sum + item.tf, 0) +
          phraseCounts.reduce((sum, item) => sum + item.count, 0),
      });
    });
  }

  hits.sort((a, b) => b.score - a.score || a.note.title.localeCompare(b.note.title));
  const top = hits[0]?.score ?? 0;
  hits.forEach((hit) => {
    hit.percent = top > 0 ? (hit.score / top) * 100 : 0;
  });

  return {
    hits,
    parsed,
    terms: positiveTerms,
    ms: performance.now() - started,
  };
}

/** Build snippet segments around the first match, safe to render as text. */
export function buildSnippet(
  note: IndexedNote,
  parsed: ParsedQuery,
  terms: string[],
): SnippetPart[] {
  const needles = unique([...parsed.phrases, ...terms]).sort((a, b) => b.length - a.length);
  const lower = note.lowerBody;
  const positions = needles
    .map((needle) => lower.indexOf(needle.toLowerCase()))
    .filter((position) => position >= 0);
  const first = positions.length ? Math.min(...positions) : 0;

  let start = Math.max(0, first - 74);
  let end = Math.min(note.body.length, first + 240);

  if (start > 0) {
    const space = note.body.indexOf(" ", start);
    if (space > start && space < first) start = space + 1;
  }
  if (end < note.body.length) {
    const space = note.body.lastIndexOf(" ", end);
    if (space > end - 30) end = space;
  }

  const slice = note.body.slice(start, end).replace(/\s+/g, " ").trim();
  const text = `${start > 0 ? "… " : ""}${slice}${end < note.body.length ? " …" : ""}`;

  if (needles.length === 0) return [{ text, hit: false }];

  const escaped = needles.map((needle) => needle.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const pattern = new RegExp(`(${escaped.join("|")})`, "gi");
  const parts: SnippetPart[] = [];
  let cursor = 0;

  for (const match of text.matchAll(pattern)) {
    const index = match.index ?? 0;
    if (index > cursor) parts.push({ text: text.slice(cursor, index), hit: false });
    parts.push({ text: match[0], hit: true });
    cursor = index + match[0].length;
  }
  if (cursor < text.length) parts.push({ text: text.slice(cursor), hit: false });

  return parts;
}
