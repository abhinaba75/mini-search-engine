/* MiniSearch — zero-build frontend controller.
   All untrusted text goes through textContent; only server-generated,
   already HTML-escaped snippets are inserted as markup (they contain <mark>). */

(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);

  const folderInput = $("folder-input");
  const indexForm = $("index-form");
  const indexBtn = $("index-btn");
  const indexBtnLabel = $("index-btn-label");
  const deleteDbBtn = $("delete-db-btn");
  const deleteDbLabel = $("delete-db-label");
  const healthBadge = $("health-badge");
  const healthText = $("health-text");
  const indexSummary = $("index-summary");
  const topbarFolder = $("topbar-folder");
  const libraryState = $("library-state");
  const libraryMetrics = $("library-metrics");
  const statNotes = $("stat-notes");
  const statSkipped = $("stat-skipped");
  const statTokens = $("stat-tokens");
  const statDuration = $("stat-duration");
  const workspaceCorpus = $("workspace-corpus");
  const watcherToggle = $("watcher-toggle");
  const searchInput = $("search-input");
  const clearBtn = $("clear-btn");
  const resultsSection = $("results");
  const resultsMeta = $("results-meta");
  const resultsStatus = $("results-status");
  const warningBanner = $("warning-banner");
  const didYouMean = $("did-you-mean");
  const resultsList = $("results-list");
  const emptyState = $("empty-state");
  const emptyExamples = $("empty-examples");
  const loadMoreBtn = $("load-more");
  const loadMoreLabel = $("load-more-label");

  const drawer = $("drawer");
  const drawerBackdrop = $("drawer-backdrop");
  const drawerClose = $("drawer-close");
  const drawerFolder = $("drawer-folder");
  const drawerSummary = $("drawer-summary");
  const skipList = $("skip-list");

  const modal = $("modal");
  const modalBackdrop = $("modal-backdrop");
  const modalClose = $("modal-close");
  const modalTitle = $("modal-title");
  const modalPath = $("modal-path");
  const modalMeta = $("modal-meta");
  const modalContent = $("modal-content");

  const toastEl = $("toast");

  const FOLDER_KEY = "minisearch.folder";
  const DEBOUNCE_MS = 200;
  const PAGE_SIZE = 20;

  const REASON_LABELS = {
    empty_file: "Empty file",
    permission_denied: "Permission denied",
    binary_file: "Binary file",
    unreadable_encoding: "Unreadable encoding",
    file_too_large: "Too large",
    broken_symlink: "Broken symlink",
    io_error: "Read error",
  };

  const state = {
    stats: null,
    query: "",
    totalHits: 0,
    shownHits: 0,
    loadingMore: false,
    requestSeq: 0,
    docRequestSeq: 0,
    timer: null,
    toastTimer: null,
    busy: false,
    modalFocus: null,
    drawerFocus: null,
  };

  /* ---------------------------------------------------------------- helpers */

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function formatMs(value) {
    const ms = Number(value) || 0;
    if (ms >= 1000) return `${(ms / 1000).toFixed(2)} s`;
    if (ms >= 10) return `${ms.toFixed(0)} ms`;
    return `${ms.toFixed(1)} ms`;
  }

  function formatNumber(value) {
    return Number(value || 0).toLocaleString();
  }

  function countText(value, singular, plural = `${singular}s`) {
    const count = Number(value) || 0;
    return `${formatNumber(count)} ${count === 1 ? singular : plural}`;
  }

  function formatBytes(value) {
    const bytes = Number(value) || 0;
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function formatDate(value) {
    if (!value) return "";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "";
    return date.toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  }

  function totalNoteCount(stats) {
    if (!stats) return 0;
    return Number(stats.indexed_count || 0) + Number(stats.unchanged_count || 0);
  }

  function setLibraryState(label, kind) {
    libraryState.textContent = label;
    libraryState.dataset.state = kind;
  }

  function storeFolder(path) {
    try {
      localStorage.setItem(FOLDER_KEY, path);
    } catch (_error) {
      /* private mode: persistence is optional */
    }
  }

  function loadFolder() {
    try {
      return localStorage.getItem(FOLDER_KEY) || "";
    } catch (_error) {
      return "";
    }
  }

  async function api(path, options = {}) {
    const config = { ...options };
    if (config.body) {
      config.headers = { "Content-Type": "application/json", ...(config.headers || {}) };
    }
    const response = await fetch(path, config);
    const text = await response.text();
    let data = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch (_error) {
        data = null;
      }
    }
    if (!response.ok) {
      let detail = data && data.detail;
      if (Array.isArray(detail)) {
        detail = detail.map((item) => item.msg || "Invalid request").join("; ");
      }
      if (!detail) detail = `Request failed (HTTP ${response.status})`;
      throw new Error(detail);
    }
    return data;
  }

  function toast(message, kind = "info") {
    toastEl.textContent = message;
    toastEl.className = `toast ${kind}`;
    toastEl.hidden = false;
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => {
      toastEl.hidden = true;
    }, 4400);
  }

  // The desktop enhancement communicates through this event instead of
  // owning a second toast timer over the same shared element.
  document.addEventListener("minisearch:toast", (event) => {
    const detail = event.detail || {};
    if (detail.message) toast(String(detail.message), detail.kind || "info");
  });

  function trapFocus(event, container) {
    const focusable = [
      ...container.querySelectorAll(
        'a[href], button:not([disabled]), input:not([disabled]), summary, [tabindex]:not([tabindex="-1"])',
      ),
    ].filter((node) => node.getClientRects().length > 0);
    if (focusable.length === 0) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  /* ------------------------------------------------------------ empty states */

  function buildExample(query, label) {
    const button = el("button", "example-chip", label || query);
    button.type = "button";
    button.addEventListener("click", () => {
      if (!query) {
        clearSearch();
        return;
      }
      searchInput.value = query;
      clearBtn.hidden = false;
      runSearch(query, true);
      searchInput.focus();
    });
    return button;
  }

  function showEmptyState(kind, options = {}) {
    resultsList.replaceChildren();
    emptyState.hidden = false;
    const title = emptyState.querySelector(".empty-title");
    const body = emptyState.querySelector(".empty-body");
    emptyExamples.replaceChildren();

    if (kind === "fresh") {
      title.textContent = "Index a folder to begin";
      body.textContent =
        "Point MiniSearch at a folder of notes and documents — text, Markdown, PDF, Word, HTML or source code. Everything is read, indexed and ranked locally — no uploads, no daemon.";
      const hint = el("span", "example-hint");
      hint.append(document.createTextNode("Suggested folder: "));
      hint.append(el("code", "", "./demo_notes"));
      emptyExamples.append(hint);
      return;
    }

    if (kind === "zero") {
      title.textContent = "No notes matched";
      body.textContent = options.query
        ? `Nothing in the index matches “${options.query}”. Try fewer words, a different spelling, or remove an -exclusion.`
        : "Try fewer words, a different spelling, or remove an -exclusion.";
      if (options.query) {
        const words = options.query
          .replace(/-?\S*"[^"]*"?/g, " ")
          .split(/\s+/)
          .filter(Boolean);
        if (words.length > 1) {
          emptyExamples.append(buildExample(words[0], `Try “${words[0]}”`));
        }
        emptyExamples.append(buildExample("", "Clear search"));
      }
      return;
    }

    if (kind === "error") {
      title.textContent = "Search is unavailable";
      body.textContent = options.message || "The search service could not answer that request.";
      return;
    }

    title.textContent = "Ready when you are";
    body.textContent =
      'Type a word or an exact "phrase". Results update as you type, ranked by Lucene BM25.';
    emptyExamples.append(
      buildExample("search engine"),
      buildExample('"exact phrase"'),
      buildExample("-draft"),
    );
  }

  function resetResults() {
    clearTimeout(state.timer);
    setLoading(false);
    resultsList.replaceChildren();
    resultsStatus.textContent = "";
    resultsMeta.replaceChildren();
    warningBanner.hidden = true;
    warningBanner.textContent = "";
    didYouMean.hidden = true;
    didYouMean.replaceChildren();
    emptyState.hidden = true;
    emptyExamples.replaceChildren();
    loadMoreBtn.hidden = true;
    loadMoreBtn.disabled = false;
    loadMoreLabel.textContent = "Show more results";
    state.query = "";
    state.totalHits = 0;
    state.shownHits = 0;
    state.loadingMore = false;
  }

  function setLoading(loading) {
    resultsList.classList.toggle("is-loading", loading);
    resultsSection.setAttribute("aria-busy", String(loading));
  }

  /* -------------------------------------------------------------- meta & notice */

  function renderMeta(data) {
    resultsMeta.replaceChildren();

    const count = el("p", "meta-count");
    count.append(el("strong", "", String(data.total_hits)));
    count.append(
      document.createTextNode(
        ` result${data.total_hits === 1 ? "" : "s"} · ${formatMs(data.duration_ms)}`,
      ),
    );
    resultsMeta.append(count);

    if (data.hits.length < data.total_hits) {
      resultsMeta.append(
        el("span", "meta-note", `Showing ${data.hits.length} of ${data.total_hits}`),
      );
    }

    const terms = el("div", "meta-terms");
    (data.parsed_terms || []).forEach((term) => {
      terms.append(el("span", "meta-chip", term));
    });
    (data.parsed_phrases || []).forEach((phrase) => {
      terms.append(el("span", "meta-chip phrase", `"${phrase}"`));
    });
    (data.excluded_terms || []).forEach((term) => {
      terms.append(el("span", "meta-chip excluded", `-${term}`));
    });
    if (terms.childElementCount > 0) resultsMeta.append(terms);
  }

  function renderSuggestion(suggestion) {
    didYouMean.replaceChildren();
    didYouMean.append(document.createTextNode("Did you mean "));
    const button = el("button", "suggest-btn", suggestion);
    button.type = "button";
    button.addEventListener("click", () => {
      searchInput.value = suggestion;
      clearBtn.hidden = false;
      runSearch(suggestion, true);
      searchInput.focus();
    });
    didYouMean.append(button, document.createTextNode("?"));
    didYouMean.hidden = false;
  }

  /* ------------------------------------------------------------------ results */

  function buildBreakdown(hit, rank) {
    const details = el("details", "why");
    const summary = el("summary", "", `Why this ranked #${rank}`);
    details.append(summary);

    const body = el("div", "why-body");
    const table = el("table", "why-table");
    const thead = document.createElement("thead");
    const headRow = document.createElement("tr");
    ["Term", "TF", "DF", "IDF", "Score"].forEach((label) => {
      const th = el("th", "", label);
      th.scope = "col";
      headRow.append(th);
    });
    thead.append(headRow);
    table.append(thead);

    const tbody = document.createElement("tbody");
    const breakdown = hit.score_breakdown || {};
    const terms = breakdown.terms || [];
    if (terms.length === 0) {
      const row = document.createElement("tr");
      const cell = el("td", "why-empty", "Exact phrase match — no standalone terms.");
      cell.colSpan = 5;
      row.append(cell);
      tbody.append(row);
    } else {
      terms.forEach((term) => {
        const row = document.createElement("tr");
        row.append(
          el("td", "", term.term),
          el("td", "", String(term.tf)),
          el("td", "", String(term.df)),
          el("td", "", Number(term.idf).toFixed(3)),
          el("td", "", Number(term.bm25_score).toFixed(3)),
        );
        tbody.append(row);
      });
    }
    table.append(tbody);
    body.append(table);

    body.append(
      el(
        "p",
        "why-meta",
        `doc length ${breakdown.doc_length} tokens · corpus avg ${Number(
          breakdown.avg_doc_length || 0,
        ).toFixed(1)} · phrase boost +${Number(breakdown.phrase_boost || 0).toFixed(
          3,
        )} · title boost +${Number(breakdown.title_boost || 0).toFixed(3)} · total ${Number(
          breakdown.total_score || hit.score,
        ).toFixed(3)}`,
      ),
    );
    body.append(
      el(
        "p",
        "why-formula",
        "IDF = ln(1 + (N − df + 0.5)/(df + 0.5)); score = IDF · tf·(k1+1) / (tf + k1·(1 − b + b·dl/avgdl)), k1 = 1.2, b = 0.75",
      ),
    );
    details.append(body);
    return details;
  }

  function buildCard(hit, rank) {
    const card = el("article", `result${rank === 1 ? " is-top" : ""}`);
    card.dataset.docId = String(hit.doc_id);

    const rankEl = el("div", "result-rank");
    rankEl.setAttribute("aria-label", `Rank ${rank}`);
    rankEl.append(el("span", "rank-number", String(rank).padStart(2, "0")));
    if (rank === 1) rankEl.append(el("span", "rank-label", "Top"));

    const body = el("div", "result-body");
    const head = el("div", "result-head");
    const titleWrap = el("div", "result-title-wrap");

    const title = el("button", "doc-link", hit.filename);
    title.type = "button";
    title.title = hit.path;
    title.id = `result-title-${rank}`;
    title.addEventListener("click", (event) => {
      event.stopPropagation();
      openDocument(hit.doc_id);
    });
    const titleHeading = el("h3", "result-title");
    titleHeading.append(title);
    const pathEl = el("p", "result-path", hit.relative_path);
    pathEl.title = hit.path;
    titleWrap.append(titleHeading, pathEl);

    const side = el("div", "result-score");
    const pct = Number(hit.normalized_pct) || 0;
    const scoreTop = el("div", "score-top");
    scoreTop.append(
      el("span", "score-value", `${pct.toFixed(1)}%`),
      el("span", "score-raw", `BM25 ${(Number(hit.score) || 0).toFixed(3)}`),
    );
    const bar = el("div", "bar");
    bar.setAttribute("role", "img");
    bar.setAttribute("aria-label", `Relevance ${pct.toFixed(1)} percent`);
    const fill = el("div", "bar-fill");
    fill.style.width = `${Math.max(2, Math.min(100, pct))}%`;
    bar.append(fill);
    side.append(scoreTop, bar);

    head.append(titleWrap, side);
    head.addEventListener("click", (event) => {
      if (event.target.closest("button, a")) return;
      openDocument(hit.doc_id);
    });
    body.append(head);

    const facts = el("div", "result-facts");
    const dot = hit.filename.lastIndexOf(".");
    if (dot > 0) {
      const extension = hit.filename.slice(dot + 1).toUpperCase().slice(0, 4);
      if (extension) facts.append(el("span", "fact fact-kind", extension));
    }
    facts.append(
      el("span", "fact", `${hit.match_count} match${hit.match_count === 1 ? "" : "es"}`),
      el("span", "fact", formatBytes(hit.size_bytes)),
    );
    const date = formatDate(hit.modified_at);
    if (date) facts.append(el("span", "fact", date));
    body.append(facts);

    const snippets = el("div", "snippets");
    (hit.snippets || []).forEach((snippet) => {
      const paragraph = el("p", "snippet");
      // Server-generated: HTML is escaped before <mark> is added.
      paragraph.innerHTML = snippet;
      snippets.append(paragraph);
    });
    body.append(snippets);

    const foot = el("div", "result-foot");
    const open = el("button", "open-note", "Open note");
    open.type = "button";
    open.addEventListener("click", () => openDocument(hit.doc_id));
    foot.append(buildBreakdown(hit, rank), open);
    body.append(foot);

    card.append(rankEl, body);
    card.setAttribute("aria-labelledby", title.id);
    return card;
  }

  function renderResults(data) {
    resultsList.replaceChildren();
    resultsStatus.textContent = "";
    emptyState.hidden = true;

    warningBanner.hidden = true;
    warningBanner.textContent = "";
    if (data.warning) {
      warningBanner.textContent = data.warning;
      warningBanner.hidden = false;
    }

    didYouMean.hidden = true;
    didYouMean.replaceChildren();
    if (data.did_you_mean) renderSuggestion(data.did_you_mean);

    renderMeta(data);

    const hits = data.hits || [];
    if (hits.length === 0) {
      showEmptyState("zero", { query: data.query });
      return;
    }
    hits.forEach((hit, index) => {
      resultsList.append(buildCard(hit, index + 1));
    });
  }

  /* ------------------------------------------------------------------- search */

  function scheduleSearch(immediate) {
    clearTimeout(state.timer);
    const query = searchInput.value;
    if (!query.trim()) {
      state.requestSeq += 1;
      resetResults();
      showEmptyState(state.stats ? "indexed" : "fresh");
      return;
    }
    if (!state.stats) {
      showEmptyState("fresh");
      return;
    }
    state.timer = setTimeout(() => runSearch(query), immediate ? 0 : DEBOUNCE_MS);
  }

  function updateResultsProgress() {
    const note = resultsMeta.querySelector(".meta-note");
    if (!note) return;
    if (state.shownHits < state.totalHits) {
      note.textContent = `Showing ${state.shownHits} of ${state.totalHits}`;
    } else {
      note.remove();
    }
  }

  function updateLoadMore() {
    const remaining = Math.max(0, state.totalHits - state.shownHits);
    if (!state.query || remaining === 0) {
      loadMoreBtn.hidden = true;
      loadMoreBtn.disabled = false;
      loadMoreLabel.textContent = "Show more results";
      return;
    }
    const next = Math.min(PAGE_SIZE, remaining);
    loadMoreBtn.hidden = false;
    loadMoreLabel.textContent = `Show ${next} more result${next === 1 ? "" : "s"}`;
  }

  async function loadMoreResults() {
    if (!state.query || state.loadingMore) return;
    if (searchInput.value !== state.query) return;
    const remaining = state.totalHits - state.shownHits;
    if (remaining <= 0) return;

    const seq = state.requestSeq;
    const query = state.query;
    const offset = state.shownHits;
    const restoreFocus = document.activeElement === loadMoreBtn;
    const firstNewIndex = resultsList.children.length;
    let firstNewTitle = null;
    state.loadingMore = true;
    loadMoreBtn.disabled = true;
    loadMoreBtn.setAttribute("aria-busy", "true");
    loadMoreLabel.textContent = "Loading…";
    resultsSection.setAttribute("aria-busy", "true");

    try {
      const data = await api(
        `/api/search?q=${encodeURIComponent(query)}&limit=${PAGE_SIZE}&offset=${offset}`,
      );
      if (seq !== state.requestSeq || query !== state.query) return;

      const hits = data.hits || [];
      hits.forEach((hit, index) => {
        resultsList.append(buildCard(hit, state.shownHits + index + 1));
      });
      firstNewTitle = resultsList.children[firstNewIndex]?.querySelector(".doc-link") || null;
      state.shownHits += hits.length;
      state.totalHits = hits.length === 0
        ? state.shownHits
        : Number(data.total_hits) || state.totalHits;
      updateResultsProgress();
      updateLoadMore();
      if (hits.length > 0) {
        const progress = state.shownHits >= state.totalHits
          ? `All ${state.totalHits} results are shown.`
          : `Showing ${state.shownHits} of ${state.totalHits}.`;
        resultsStatus.textContent =
          `Loaded ${hits.length} more result${hits.length === 1 ? "" : "s"}. ${progress}`;
      } else {
        resultsStatus.textContent = "No more results.";
      }
    } catch (error) {
      if (seq === state.requestSeq) {
        toast(`Could not load more results: ${error.message}`, "error");
      }
    } finally {
      state.loadingMore = false;
      loadMoreBtn.disabled = false;
      loadMoreBtn.removeAttribute("aria-busy");
      if (seq === state.requestSeq) {
        resultsSection.setAttribute("aria-busy", "false");
        updateLoadMore();
        if (restoreFocus) {
          if (!loadMoreBtn.hidden) loadMoreBtn.focus();
          else if (firstNewTitle) firstNewTitle.focus();
          else searchInput.focus();
        }
      }
    }
  }

  async function runSearch(query, immediate = false) {
    if (immediate) clearTimeout(state.timer);
    if (!state.stats) return;
    if (!query.trim()) {
      clearSearch();
      return;
    }
    const seq = ++state.requestSeq;
    loadMoreBtn.hidden = true;
    setLoading(true);
    try {
      const data = await api(
        `/api/search?q=${encodeURIComponent(query)}&limit=${PAGE_SIZE}`,
      );
      if (seq !== state.requestSeq) return;
      state.query = query;
      state.totalHits = Number(data.total_hits) || 0;
      state.shownHits = (data.hits || []).length;
      renderResults(data);
      updateLoadMore();
    } catch (error) {
      if (seq !== state.requestSeq) return;
      resetResults();
      showEmptyState("error", { message: error.message });
      toast(`Search failed: ${error.message}`, "error");
    } finally {
      if (seq === state.requestSeq) setLoading(false);
    }
  }

  function onSearchInput() {
    clearBtn.hidden = !searchInput.value;
    scheduleSearch(false);
  }

  function clearSearch() {
    clearTimeout(state.timer);
    searchInput.value = "";
    clearBtn.hidden = true;
    state.requestSeq += 1;
    resetResults();
    showEmptyState(state.stats ? "indexed" : "fresh");
    searchInput.focus();
  }

  /* ------------------------------------------------------------------ indexing */

  function renderSummary(stats) {
    indexSummary.hidden = false;
    const parts = [
      `${formatNumber(stats.indexed_count)} new`,
      `${formatNumber(stats.unchanged_count)} unchanged`,
    ];
    if (Number(stats.removed_count) > 0) {
      parts.push(`${formatNumber(stats.removed_count)} removed`);
    }
    indexSummary.textContent = `Last run: ${parts.join(" · ")}`;
  }

  function setSearchEnabled(enabled) {
    searchInput.disabled = !enabled;
    watcherToggle.disabled = !enabled;
    if (!enabled) watcherToggle.checked = false;
  }

  function setBusy(busy) {
    state.busy = busy;
    indexBtn.disabled = busy;
    folderInput.disabled = busy;
    if (deleteDbBtn) deleteDbBtn.disabled = busy;
    indexBtn.setAttribute("aria-busy", String(busy));
    indexBtnLabel.textContent = busy ? "Indexing…" : "Index folder";
    if (busy) {
      setLibraryState("Indexing", "busy");
      indexSummary.hidden = false;
      indexSummary.textContent = "Reading folder and building the index…";
    } else if (state.stats) {
      setLibraryState(
        state.stats.watcher_active ? "Watching" : "Indexed",
        state.stats.watcher_active ? "watching" : "ready",
      );
      renderSummary(state.stats);
    } else {
      setLibraryState("Not indexed", "empty");
      indexSummary.hidden = true;
      indexSummary.textContent = "";
    }
  }

  function applyStats(stats) {
    state.stats = stats;
    const notes = totalNoteCount(stats);
    const skipped = Number(stats.skipped_count) || 0;
    const folder = stats.folder_path || "";

    folderInput.value = folder || folderInput.value;
    topbarFolder.textContent = folder || "No folder indexed";
    topbarFolder.title = folder || "No folder indexed";
    healthBadge.hidden = false;
    healthBadge.classList.toggle("has-skips", skipped > 0);
    healthText.textContent =
      skipped > 0
        ? `${countText(notes, "note")} · ${formatNumber(skipped)} skipped`
        : countText(notes, "note");
    watcherToggle.checked = Boolean(stats.watcher_active);
    setSearchEnabled(true);
    setLibraryState(
      stats.watcher_active ? "Watching" : "Indexed",
      stats.watcher_active ? "watching" : "ready",
    );

    libraryMetrics.hidden = false;
    statNotes.textContent = formatNumber(notes);
    statSkipped.textContent = formatNumber(skipped);
    statSkipped.parentElement.classList.toggle("is-warning", skipped > 0);
    statTokens.textContent = formatNumber(stats.total_tokens);
    statDuration.textContent = formatMs(stats.duration_ms);
    if (deleteDbBtn) deleteDbBtn.hidden = false;

    renderSummary(stats);
    storeFolder(folder || folderInput.value);

    searchInput.placeholder = notes
      ? `Search ${countText(notes, "note")}…`
      : 'Search words, "exact phrases", or -exclude';
    workspaceCorpus.textContent = notes
      ? `${countText(notes, "note")} · ${countText(stats.total_tokens, "token")} · indexed in ${formatMs(stats.duration_ms)}`
      : "No notes indexed yet — choose a folder to begin.";
  }

  function resetLibraryUI() {
    state.stats = null;
    setSearchEnabled(false);
    if (deleteDbBtn) deleteDbBtn.hidden = true;
    healthBadge.hidden = true;
    healthBadge.classList.remove("has-skips");
    libraryMetrics.hidden = true;
    indexSummary.hidden = true;
    indexSummary.textContent = "";
    setLibraryState("Not indexed", "empty");
    topbarFolder.textContent = "No folder indexed";
    topbarFolder.title = "No folder indexed";
    searchInput.placeholder = "Index a folder to start searching";
    workspaceCorpus.textContent = "Index a folder to make your notes searchable.";
  }

  async function indexFolder(event) {
    event.preventDefault();
    if (state.busy) return;
    const folder = folderInput.value.trim();
    if (!folder) {
      toast("Enter a folder path to index.", "error");
      folderInput.focus();
      return;
    }

    clearTimeout(state.timer);
    setBusy(true);
    try {
      const stats = await api("/api/index", {
        method: "POST",
        body: JSON.stringify({ folder_path: folder, incremental: true }),
      });
      applyStats(stats);
      const notes = totalNoteCount(stats);
      toast(
        stats.indexed_count > 0
          ? `Indexed ${countText(stats.indexed_count, "new note")} · ${countText(notes, "note")} ready.`
          : `Index up to date · ${countText(notes, "note")} ready.`,
        "success",
      );
      if (searchInput.value.trim()) {
        runSearch(searchInput.value, true);
      } else {
        resetResults();
        showEmptyState("indexed");
        searchInput.focus();
      }
    } catch (error) {
      toast(error.message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function deleteDatabase() {
    if (state.busy || !state.stats) return;
    if (
      !window.confirm(
        "Delete the local search database? Your original note files will not be touched.",
      )
    ) {
      return;
    }

    clearTimeout(state.timer);
    state.busy = true;
    indexBtn.disabled = true;
    folderInput.disabled = true;
    watcherToggle.disabled = true;
    if (deleteDbBtn) {
      deleteDbBtn.disabled = true;
      deleteDbBtn.setAttribute("aria-busy", "true");
    }
    if (deleteDbLabel) deleteDbLabel.textContent = "Deleting…";

    try {
      const result = await api("/api/index", { method: "DELETE" });
      if (!modal.hidden) closeModal();
      if (!drawer.hidden) closeDrawer();
      searchInput.value = "";
      clearBtn.hidden = true;
      state.requestSeq += 1;
      resetResults();
      resetLibraryUI();
      showEmptyState("fresh");
      const freed = Number(result && result.freed_bytes) || 0;
      toast(
        freed > 0
          ? `Deleted search database (${formatBytes(freed)} freed). Your notes were not touched.`
          : "Deleted search database. Your notes were not touched.",
        "success",
      );
    } catch (error) {
      toast(`Could not delete database: ${error.message}`, "error");
    } finally {
      state.busy = false;
      indexBtn.disabled = false;
      folderInput.disabled = false;
      if (deleteDbBtn) {
        deleteDbBtn.disabled = false;
        deleteDbBtn.removeAttribute("aria-busy");
      }
      if (deleteDbLabel) deleteDbLabel.textContent = "Delete database";
      if (state.stats) {
        watcherToggle.disabled = false;
      }
    }
  }

  /* ------------------------------------------------------------------ watcher */

  async function toggleWatcher() {
    if (!state.stats) {
      watcherToggle.checked = false;
      toast("Index a folder before watching it.", "error");
      return;
    }
    const enabled = watcherToggle.checked;
    watcherToggle.disabled = true;
    try {
      const result = await api("/api/watcher", {
        method: "POST",
        body: JSON.stringify({ enabled }),
      });
      watcherToggle.checked = Boolean(result.watcher_active);
      state.stats.watcher_active = Boolean(result.watcher_active);
      setLibraryState(
        result.watcher_active ? "Watching" : "Indexed",
        result.watcher_active ? "watching" : "ready",
      );
      toast(
        result.watcher_active
          ? "Watching the folder for changes."
          : "Folder watching stopped.",
        "success",
      );
    } catch (error) {
      watcherToggle.checked = !enabled;
      toast(error.message, "error");
    } finally {
      watcherToggle.disabled = false;
    }
  }

  /* ------------------------------------------------------------------- drawer */

  function renderSkipped(stats) {
    skipList.replaceChildren();
    drawerFolder.textContent = stats.folder_path || "";
    drawerSummary.textContent =
      `${countText(totalNoteCount(stats), "note")} · ${formatNumber(stats.skipped_count)} skipped · ` +
      `${formatNumber(stats.total_scanned)} scanned`;

    const skipped = stats.skipped_files || [];
    if (skipped.length === 0) {
      skipList.append(
        el("p", "drawer-empty", "Nothing skipped — every candidate file was readable."),
      );
      return;
    }

    const groups = new Map();
    skipped.forEach((file) => {
      const reason = REASON_LABELS[file.reason] ? file.reason : "io_error";
      if (!groups.has(reason)) groups.set(reason, []);
      groups.get(reason).push(file);
    });

    const order = Object.keys(REASON_LABELS);
    [...groups.keys()]
      .sort((a, b) => order.indexOf(a) - order.indexOf(b))
      .forEach((reason) => {
        const group = el("section", "skip-group");
        const head = el("h3", "skip-group-head");
        const dot = el("span", "reason-dot");
        dot.dataset.reason = reason;
        head.append(dot, document.createTextNode(REASON_LABELS[reason]));
        head.append(el("span", "skip-count", String(groups.get(reason).length)));
        group.append(head);
        groups.get(reason).forEach((file) => {
          const item = el("div", "skip-item");
          item.append(
            el("span", "skip-file", file.filename),
            el("span", "skip-path", file.path),
            el("p", "skip-detail", file.detail),
          );
          group.append(item);
        });
        skipList.append(group);
      });
  }

  function openDrawer() {
    if (!state.stats) {
      toast("Index a folder to see folder health.", "error");
      return;
    }
    state.drawerFocus = document.activeElement;
    renderSkipped(state.stats);
    drawer.hidden = false;
    drawerBackdrop.hidden = false;
    drawer.setAttribute("aria-hidden", "false");
    document.body.classList.add("no-scroll");
    requestAnimationFrame(() => drawer.classList.add("open"));
    drawerClose.focus();
  }

  function closeDrawer() {
    drawer.classList.remove("open");
    drawer.hidden = true;
    drawerBackdrop.hidden = true;
    drawer.setAttribute("aria-hidden", "true");
    if (modal.hidden) document.body.classList.remove("no-scroll");
    if (state.drawerFocus && document.contains(state.drawerFocus)) {
      state.drawerFocus.focus();
    }
    state.drawerFocus = null;
  }

  /* -------------------------------------------------------------------- modal */

  function openDocument(docId) {
    const seq = ++state.docRequestSeq;
    modal.dataset.docId = String(docId);
    state.modalFocus = document.activeElement;
    modalTitle.textContent = "Loading note…";
    modalPath.textContent = "";
    modalMeta.textContent = "";
    modalContent.textContent = "Fetching the full note…";
    modal.hidden = false;
    modalBackdrop.hidden = false;
    modal.setAttribute("aria-hidden", "false");
    modal.setAttribute("aria-busy", "true");
    document.body.classList.add("no-scroll");
    modalClose.focus();

    api(`/api/documents/${docId}`)
      .then((doc) => {
        if (seq !== state.docRequestSeq) return;
        modalTitle.textContent = doc.filename;
        modalPath.textContent = doc.relative_path;
        modalMeta.textContent =
          `${formatNumber(doc.word_count)} words · ${formatBytes(doc.size_bytes)} · ` +
          `${doc.encoding}`;
        modalContent.textContent = doc.content;
        modal.setAttribute("aria-busy", "false");
      })
      .catch((error) => {
        if (seq !== state.docRequestSeq) return;
        modalTitle.textContent = "Note unavailable";
        modalMeta.textContent = "";
        modalContent.textContent = error.message;
        modal.setAttribute("aria-busy", "false");
        toast(`Could not open note: ${error.message}`, "error");
      });
  }

  function closeModal() {
    state.docRequestSeq += 1;
    delete modal.dataset.docId;
    modal.hidden = true;
    modalBackdrop.hidden = true;
    modal.setAttribute("aria-hidden", "true");
    modal.setAttribute("aria-busy", "false");
    if (drawer.hidden) document.body.classList.remove("no-scroll");
    if (state.modalFocus && document.contains(state.modalFocus)) {
      state.modalFocus.focus();
    }
    state.modalFocus = null;
  }

  /* --------------------------------------------------------------------- boot */

  async function refreshStats() {
    try {
      const stats = await api("/api/stats");
      if (stats && stats.indexed !== false && typeof stats.folder_path === "string") {
        applyStats(stats);
        if (!searchInput.value.trim()) {
          resetResults();
          showEmptyState("indexed");
        }
      } else {
        resetLibraryUI();
        showEmptyState("fresh");
      }
    } catch (error) {
      resetLibraryUI();
      showEmptyState("fresh");
      toast(`Could not reach the search service: ${error.message}`, "error");
    }
  }

  function bindEvents() {
    indexForm.addEventListener("submit", indexFolder);
    if (deleteDbBtn) deleteDbBtn.addEventListener("click", deleteDatabase);
    searchInput.addEventListener("input", onSearchInput);
    searchInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        if (!searchInput.value.trim()) {
          scheduleSearch(true);
        } else {
          runSearch(searchInput.value, true);
        }
      }
    });
    clearBtn.addEventListener("click", clearSearch);
    loadMoreBtn.addEventListener("click", loadMoreResults);
    healthBadge.addEventListener("click", openDrawer);
    drawerClose.addEventListener("click", closeDrawer);
    drawerBackdrop.addEventListener("click", closeDrawer);
    modalClose.addEventListener("click", closeModal);
    modalBackdrop.addEventListener("click", closeModal);
    watcherToggle.addEventListener("change", toggleWatcher);

    document.addEventListener("keydown", (event) => {
      if (event.key === "Tab") {
        if (!modal.hidden) {
          trapFocus(event, modal);
          return;
        }
        if (!drawer.hidden) {
          trapFocus(event, drawer);
          return;
        }
      }

      const target = event.target;
      const typing =
        target instanceof HTMLElement &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.isContentEditable);
      if (
        event.key === "/" &&
        !typing &&
        !event.metaKey &&
        !event.ctrlKey &&
        !event.altKey
      ) {
        if (!modal.hidden || !drawer.hidden) return;
        event.preventDefault();
        searchInput.focus();
        searchInput.select();
        return;
      }
      if (event.key === "Escape") {
        if (!modal.hidden) {
          closeModal();
        } else if (!drawer.hidden) {
          closeDrawer();
        }
      }
    });
  }

  function init() {
    folderInput.value = loadFolder();
    setSearchEnabled(false);
    bindEvents();
    refreshStats();
  }

  init();
})();
