/* MiniSearch landing page.
   The sample index is tiny, local and intentionally real: tokenize, score with
   BM25, rank, then show the same term evidence the desktop app exposes. */
(() => {
  "use strict";

  document.documentElement.classList.add("js");

  const $ = (id) => document.getElementById(id);

  /* ------------------------------------------------------------- sample data */

  const NOTES = [
    {
      id: "ranking",
      title: "How BM25 actually ranks",
      path: "search/ranking.md",
      body:
        "BM25 rewards a term that is rare in the corpus. For each query term it multiplies inverse document frequency by a saturated term frequency. The IDF formula is ln(1 + (N - df + 0.5) / (df + 0.5)). Term frequency saturates with k1 = 1.2 and b = 0.75 normalizes for document length. A ranking with positive IDF never rounds to negative zero. Exact phrase boosts and filename boosts are added after the term score.",
    },
    {
      id: "experiments",
      title: "A ranking experiment log",
      path: "search/experiments.md",
      body:
        "The ranking changed when k1 moved from 1.2 to 1.6. Phrase boosts stayed honest. A short note still beat a long note that repeated the term. This experiment log records the query, the top result, the BM25 evidence and the order after each change. Ranking is a product decision, not a magic number.",
    },
    {
      id: "operators",
      title: "Notes on query operators",
      path: "search/operators.md",
      body:
        "Use a quoted exact phrase to require token positions, or a minus prefix to exclude a term. A query such as ranking -draft keeps the result set focused. Stray punctuation is harmless: c++, foo-bar, unbalanced quotes and operators such as NEAR are treated as literal text. Every clause is quoted before it reaches SQLite FTS5.",
    },
    {
      id: "index",
      title: "Inside the inverted index",
      path: "engine/index.md",
      body:
        "SQLite FTS5 stores the inverted index and token positions. A second postings table keeps term frequency by document so the Python ranker can calculate BM25 without asking FTS5 for a score. Candidate retrieval is fast; reranking stays explainable. The index is one .db file with WAL enabled, never a service to operate.",
    },
    {
      id: "health",
      title: "Folder health is a feature",
      path: "ingestion/folder-health.md",
      body:
        "A notes folder is never tidy. Empty files, binary exports, permission errors and broken symlinks should not abort a scan. Each file is read inside its own guard and skipped with a visible reason. UTF-32 and UTF-16 byte order marks are checked before NUL bytes, because a valid UTF-16 note contains NUL bytes in plain ASCII. Folder health turns a bad file into a diagnostic instead of a crash.",
    },
    {
      id: "xss",
      title: "Escaping is not optional",
      path: "frontend/xss.md",
      body:
        "Snippet text is HTML-escaped before mark tags are added. That keeps a note containing a literal script tag from becoming executable. XSS is a test in the suite, not a promise in a README. The UI only ever trusts the escaped snippet generated on the server; the full note is inserted with textContent.",
    },
    {
      id: "watcher",
      title: "The watcher, with a debounce",
      path: "engine/watcher.md",
      body:
        "A watchdog observer notices file changes and waits for a quiet moment before reindexing. The debounce avoids ten scans for one save from an editor. If the watcher is unavailable, search still works and the UI reports it as off. Reindexing is incremental: unchanged notes keep their postings, deleted notes disappear, and folder health is refreshed.",
    },
    {
      id: "draft",
      title: "A draft I keep ignoring",
      path: "drafts/roadmap-draft.md",
      body:
        "This draft roadmap mentions ranking, semantic search and a hundred future ideas. It is intentionally not polished. Excluding the word draft with ranking -draft is a small demonstration of query syntax. The actual shipped scope stays local and explainable.",
    },
  ].map((note) => {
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

  const N = NOTES.length;
  const AVG_LENGTH = NOTES.reduce((sum, note) => sum + note.wordCount, 0) / N;
  const K1 = 1.2;
  const B = 0.75;

  /* ------------------------------------------------------------------ helpers */

  function tokenize(text) {
    return (String(text).toLowerCase().match(/[\p{L}\p{N}]+/gu) || []);
  }

  function unique(items) {
    return [...new Set(items.filter(Boolean))];
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function countOccurrences(haystack, needle) {
    if (!needle) return 0;
    let count = 0;
    let cursor = 0;
    while ((cursor = haystack.indexOf(needle, cursor)) !== -1) {
      count += 1;
      cursor += needle.length;
    }
    return count;
  }

  function escapeRegExp(text) {
    return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function plural(count, singular, pluralWord) {
    return count === 1 ? singular : pluralWord || `${singular}s`;
  }

  function parseQuery(raw) {
    const phrases = [];
    const remainder = raw.replace(/"([^"]*)"/g, (_match, phrase) => {
      const clean = phrase.trim().toLowerCase();
      if (clean) phrases.push(clean);
      return " ";
    });
    const terms = [];
    const excluded = [];
    remainder.split(/\s+/).filter(Boolean).forEach((chunk) => {
      const negated = chunk.startsWith("-") && chunk.length > 1;
      const text = negated ? chunk.slice(1) : chunk;
      tokenize(text).forEach((token) => {
        (negated ? excluded : terms).push(token);
      });
    });
    return {
      phrases: unique(phrases),
      terms: unique(terms),
      excluded: unique(excluded),
    };
  }

  function scoreNotes(parsed) {
    const positiveTerms = unique([
      ...parsed.terms,
      ...parsed.phrases.flatMap((phrase) => tokenize(phrase)),
    ]);
    if (positiveTerms.length === 0) return [];

    const documentFrequency = new Map();
    positiveTerms.forEach((term) => {
      documentFrequency.set(
        term,
        NOTES.reduce((count, note) => count + (note.tokenSet.has(term) ? 1 : 0), 0),
      );
    });

    const idf = new Map();
    positiveTerms.forEach((term) => {
      const df = documentFrequency.get(term) || 0;
      idf.set(term, Math.log(1 + (N - df + 0.5) / (df + 0.5)));
    });

    const scored = [];
    NOTES.forEach((note) => {
      if (parsed.excluded.some((term) => note.tokenSet.has(term))) return;

      const phraseOccurrences = parsed.phrases.map((phrase) => ({
        phrase,
        count: countOccurrences(note.lowerBody, phrase),
        words: tokenize(phrase).length,
      }));
      if (phraseOccurrences.some((item) => item.count === 0)) return;

      const termData = positiveTerms
        .map((term) => {
          const tf = note.tokens.filter((token) => token === term).length;
          const df = documentFrequency.get(term) || 0;
          const weight = idf.get(term) || 0;
          const denominator =
            tf + K1 * (1 - B + B * (note.wordCount / Math.max(AVG_LENGTH, 1)));
          const bm25 = tf ? (weight * (tf * (K1 + 1))) / denominator : 0;
          return { term, tf, df, idf: weight, bm25 };
        })
        .filter((item) => item.tf > 0 || note.titleTokens.has(item.term));

      if (termData.length === 0) return;

      const termScore = termData.reduce((sum, item) => sum + item.bm25, 0);
      const titleBoost =
        0.5 *
        positiveTerms.reduce(
          (sum, term) => sum + (note.titleTokens.has(term) ? idf.get(term) || 0 : 0),
          0,
        );
      const phraseBoost = phraseOccurrences.reduce(
        (sum, item) => sum + 0.5 * item.words * item.count,
        0,
      );
      const total = termScore + titleBoost + phraseBoost;
      if (total <= 0) return;

      scored.push({
        note,
        termData,
        titleBoost,
        phraseBoost,
        score: total,
        matchCount:
          termData.reduce((sum, item) => sum + item.tf, 0) +
          phraseOccurrences.reduce((sum, item) => sum + item.count, 0),
      });
    });

    scored.sort((a, b) => b.score - a.score || a.note.title.localeCompare(b.note.title));
    return scored;
  }

  function snippetFor(note, parsed, positiveTerms) {
    const needles = [...parsed.phrases, ...positiveTerms].filter(Boolean);
    const lower = note.lowerBody;
    const positions = needles
      .map((needle) => lower.indexOf(needle.toLowerCase()))
      .filter((position) => position >= 0);
    const first = positions.length ? Math.min(...positions) : 0;
    let start = Math.max(0, first - 76);
    let end = Math.min(note.body.length, first + 238);
    if (start > 0) {
      const space = note.body.indexOf(" ", start);
      if (space > start && space < first) start = space + 1;
    }
    if (end < note.body.length) {
      const space = note.body.lastIndexOf(" ", end);
      if (space > end - 30) end = space;
    }
    const text = note.body
      .slice(start, end)
      .replace(/\s+/g, " ")
      .trim();
    return `${start > 0 ? "… " : ""}${text}${end < note.body.length ? " …" : ""}`;
  }

  function appendHighlighted(parent, text, parsed, positiveTerms) {
    const words = unique([
      ...positiveTerms,
      ...parsed.phrases.flatMap((phrase) => tokenize(phrase)),
    ]).sort((a, b) => b.length - a.length);
    if (words.length === 0) {
      parent.textContent = text;
      return;
    }
    const pattern = new RegExp(`(${words.map(escapeRegExp).join("|")})`, "gi");
    let cursor = 0;
    for (const match of text.matchAll(pattern)) {
      if (match.index > cursor) {
        parent.append(document.createTextNode(text.slice(cursor, match.index)));
      }
      parent.append(el("mark", "", match[0]));
      cursor = match.index + match[0].length;
    }
    if (cursor < text.length) parent.append(document.createTextNode(text.slice(cursor)));
  }

  function buildWhy(hit) {
    const details = el("details", "demo-why");
    details.append(el("summary", "", "Why this ranked"));

    const table = el("div", "demo-why-table");
    const head = el("div", "demo-why-row demo-why-head");
    ["Term", "TF", "DF", "IDF", "BM25"].forEach((label) => head.append(el("span", "", label)));
    table.append(head);

    hit.termData.forEach((term) => {
      const row = el("div", "demo-why-row");
      row.append(
        el("span", "", term.term),
        el("span", "", String(term.tf)),
        el("span", "", String(term.df)),
        el("span", "", term.idf.toFixed(3)),
        el("span", "", term.bm25.toFixed(3)),
      );
      table.append(row);
    });
    details.append(table);
    details.append(
      el(
        "p",
        "demo-why-note",
        `title boost +${hit.titleBoost.toFixed(3)} · phrase boost +${hit.phraseBoost.toFixed(
          3,
        )} · total ${hit.score.toFixed(3)} · ${hit.note.wordCount} tokens`,
      ),
    );
    return details;
  }

  function renderResults(hits, parsed, positiveTerms, duration) {
    const results = $("demo-results");
    const empty = $("demo-empty");
    const meta = $("demo-meta");
    results.replaceChildren();
    meta.replaceChildren();

    const count = hits.length;
    const metaStrong = el("strong", "", `${count} ${plural(count, "result")}`);
    meta.append(metaStrong);
    meta.append(
      el("span", "", `for “${$("demo-search").value.trim() || "everything"}”`),
      el("span", "", `${duration.toFixed(1)} ms`),
      el("span", "", "BM25 reranked in this tab"),
    );

    if (count === 0) {
      empty.hidden = false;
      empty.querySelector(".demo-empty-title").textContent = positiveTerms.length
        ? "No notes matched."
        : "Add a word or phrase.";
      empty.querySelector("p:last-child").textContent = positiveTerms.length
        ? "Try fewer words or remove an exclusion. Stray punctuation is harmless."
        : "Exclusion-only queries need at least one positive term, just like the real engine.";
      return;
    }
    empty.hidden = true;

    const topScore = hits[0].score;
    hits.slice(0, 6).forEach((hit, index) => {
      const article = el("article", `demo-result${index === 0 ? " is-top" : ""}`);
      const rank = el("div", "demo-rank");
      rank.append(el("span", "", String(index + 1).padStart(2, "0")));
      if (index === 0) rank.append(el("small", "", "Top"));

      const body = el("div", "demo-result-body");
      const titleRow = el("div", "demo-result-title-row");
      const titleWrap = el("div");
      const title = el("h3", "demo-result-title", hit.note.title);
      titleWrap.append(title, el("p", "demo-result-path", hit.note.path));

      const score = el("div", "demo-score");
      const pct = Math.round((hit.score / topScore) * 1000) / 10;
      score.append(
        el("span", "demo-score-pct", `${pct.toFixed(1)}%`),
        el("span", "demo-score-raw", `BM25 ${hit.score.toFixed(2)}`),
      );
      const bar = el("span", "demo-score-bar");
      const fill = el("b");
      fill.style.width = `${Math.max(4, pct)}%`;
      bar.append(fill);
      score.append(bar);
      titleRow.append(titleWrap, score);

      const snippet = el("p", "demo-snippet");
      appendHighlighted(
        snippet,
        snippetFor(hit.note, parsed, positiveTerms),
        parsed,
        positiveTerms,
      );

      const facts = el("p", "demo-facts");
      const ext = hit.note.path.split(".").pop().toUpperCase();
      facts.append(
        el("span", "", ext),
        el("span", "", `${hit.matchCount} ${plural(hit.matchCount, "match", "matches")}`),
        el("span", "", `${hit.note.wordCount} tokens`),
      );

      body.append(titleRow, snippet, facts, buildWhy(hit));
      article.append(rank, body);
      results.append(article);
    });

    if (hits.length > 6) {
      meta.append(el("span", "", `showing 6 of ${hits.length}`));
    }
  }

  function runDemoSearch() {
    const input = $("demo-search");
    if (!input) return;
    const started = performance.now();
    const parsed = parseQuery(input.value);
    const positiveTerms = unique([
      ...parsed.terms,
      ...parsed.phrases.flatMap((phrase) => tokenize(phrase)),
    ]);
    const hits = scoreNotes(parsed);
    renderResults(hits, parsed, positiveTerms, performance.now() - started);
  }

  /* ---------------------------------------------------------------- page chrome */

  function setupMenu() {
    const toggle = $("menu-toggle");
    const nav = $("site-nav");
    if (!toggle || !nav) return;

    const setOpen = (open) => {
      toggle.setAttribute("aria-expanded", String(open));
      toggle.querySelector(".sr-only").textContent = open ? "Close navigation" : "Open navigation";
      nav.classList.toggle("is-open", open);
      document.body.classList.toggle("menu-open", open);
    };

    toggle.addEventListener("click", () => {
      setOpen(toggle.getAttribute("aria-expanded") !== "true");
    });
    nav.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => setOpen(false));
    });
    document.addEventListener("click", (event) => {
      if (!nav.classList.contains("is-open")) return;
      if (nav.contains(event.target) || toggle.contains(event.target)) return;
      setOpen(false);
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && nav.classList.contains("is-open")) {
        setOpen(false);
        toggle.focus();
      }
    });
  }

  function setupReveal() {
    const items = document.querySelectorAll(".reveal");
    if (!("IntersectionObserver" in window)) {
      items.forEach((item) => item.classList.add("is-visible"));
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.08 },
    );
    items.forEach((item) => observer.observe(item));
  }

  function setupDemo() {
    const input = $("demo-search");
    if (!input) return;
    input.addEventListener("input", runDemoSearch);
    document.querySelectorAll("[data-query]").forEach((chip) => {
      chip.addEventListener("click", () => {
        input.value = chip.dataset.query;
        input.focus();
        input.setSelectionRange(input.value.length, input.value.length);
        runDemoSearch();
      });
    });
    document.addEventListener("keydown", (event) => {
      const target = event.target;
      const typing =
        target instanceof HTMLElement &&
        (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable);
      if (event.key === "/" && !typing && !event.metaKey && !event.ctrlKey && !event.altKey) {
        event.preventDefault();
        input.focus();
        input.select();
      }
    });
    runDemoSearch();
  }

  const BUILDS = {
    any: {
      title: "Start from the source",
      code: [
        "git clone https://github.com/abhinaba75/mini-search-engine.git",
        "cd mini-search-engine",
        "python -m venv .venv",
        "source .venv/bin/activate",
        'pip install -e ".[dev]" -r desktop/requirements.txt',
        "python -m desktop.app --self-test",
      ].join("\n"),
      note: "Builds are never cross-compiled. Use the target OS or the included CI workflow.",
    },
    macos: {
      title: "Build the macOS app",
      code: [
        "python -m venv .venv",
        "source .venv/bin/activate",
        'pip install -e ".[dev]" -r desktop/requirements.txt',
        "python -m desktop.app --self-test",
        "python desktop/build.py --target macos",
      ].join("\n"),
      note: "py2app produces a .app and .dmg on macOS. Unsigned builds use the right-click Open path.",
    },
    windows: {
      title: "Build the Windows app",
      code: [
        "python -m venv .venv",
        ".\\.venv\\Scripts\\activate",
        'pip install -e ".[dev]" -r desktop/requirements.txt',
        "python -m desktop.app --self-test",
        "python desktop/build.py --target windows",
      ].join("\n"),
      note: "PyInstaller builds a portable onedir ZIP. WebView2 is required and included on current Windows.",
    },
    linux: {
      title: "Build the Linux app",
      code: [
        "python -m venv .venv",
        "source .venv/bin/activate",
        'pip install -e ".[dev]" -r desktop/requirements.txt',
        "python -m desktop.app --self-test",
        "python desktop/build.py --target linux",
      ].join("\n"),
      note: "Linux bundles Qt WebEngine through PySide6. The portable ZIP is the tested artifact.",
    },
  };

  function setupBuildTabs() {
    const tabs = [...document.querySelectorAll(".build-tab")];
    const code = $("build-code");
    const title = $("build-code-title");
    const note = $("build-note");
    const copy = $("copy-build");
    const panel = $("build-panel");
    if (!tabs.length || !code || !title || !note) return;

    let active = "any";
    const select = (platform, focus = false) => {
      if (!BUILDS[platform]) return;
      active = platform;
      tabs.forEach((tab) => {
        const selected = tab.dataset.platform === platform;
        tab.classList.toggle("is-active", selected);
        tab.setAttribute("aria-selected", String(selected));
        tab.setAttribute("tabindex", selected ? "0" : "-1");
        if (selected && panel) panel.setAttribute("aria-labelledby", tab.id);
        if (selected && focus) tab.focus();
      });
      title.textContent = BUILDS[platform].title;
      code.textContent = BUILDS[platform].code;
      note.textContent = BUILDS[platform].note;
    };

    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => select(tab.dataset.platform));
      tab.addEventListener("keydown", (event) => {
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
        event.preventDefault();
        let next = index;
        if (event.key === "ArrowRight") next = (index + 1) % tabs.length;
        if (event.key === "ArrowLeft") next = (index - 1 + tabs.length) % tabs.length;
        if (event.key === "Home") next = 0;
        if (event.key === "End") next = tabs.length - 1;
        select(tabs[next].dataset.platform, true);
      });
    });

    select(active);

    if (copy) {
      copy.addEventListener("click", async () => {
        const text = BUILDS[active].code;
        try {
          await navigator.clipboard.writeText(text);
          copy.textContent = "Copied";
        } catch (_error) {
          copy.textContent = "Select code";
          code.focus();
        }
        setTimeout(() => {
          copy.textContent = "Copy";
        }, 1800);
      });
    }
  }

  setupMenu();
  setupReveal();
  setupDemo();
  setupBuildTabs();
})();
