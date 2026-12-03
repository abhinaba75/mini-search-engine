# MiniSearch Desktop — cross-platform app design and improvement brainstorm

**Status:** proposal for approval. No product code has been changed; the
brainstorming gate is still closed.
**Date:** 2026-12-03
**Scope:** turn the existing Python/FastAPI/SQLite search engine into a
double-clickable app on macOS, Windows and Linux, then decide what else is
worth adding before submission.

---

## 0. The short version

- **Keep the engine and the UI.** Wrap the existing FastAPI app in a native
  desktop window. Do not rewrite the search engine or the frontend.
- **Recommended shell: pywebview.** Use **py2app on macOS** and
  **PyInstaller on Windows and Linux**, which is the packager split
  pywebview's own freezing guide recommends. On Linux, bundle **Qt
  (PySide6)** so the app does not depend on the user's WebKitGTK.
- **Linux is the constraint that decides the shell.** Briefcase cannot ship a
  WebKit2 app as an AppImage; Toga's Linux WebView requirements still center
  on WebKit2/GTK. Tauri is the smaller/polished alternative but adds Rust,
  Node and sidecar lifecycle work.
- **Ship the easiest artifacts first** (`.app`, no-install ZIP, AppImage),
  then add the double-click installers (DMG, Inno Setup, `.deb`). For Ubuntu,
  the `.deb` is the primary final install; the AppImage is the portable
  fallback. Signing is optional for a class submission if the unsigned-launch
  instructions are clear.
- **Windows offline needs a decision, not a hope.** Windows 11 includes
  WebView2 and updated Windows 10 usually does, but a clean/air-gapped Windows
  10 may not. The submitted installer bundles the **WebView2 Fixed Version**
  runtime (Microsoft's fixed binaries are over 250 MB); a lite ZIP documents
  the prerequisite.
- **The highest-value additions are not new ranking algorithms.** They are a
  bundled Demo Lab, a better ranking explainer/Ranking Lab, folder picking and
  onboarding, pagination, filters/history/keyboard flow, and visible folder
  health. Semantic search and PDF/Office ingestion are post-submission work.
- **One decision blocks the plan:** approve the pywebview shell with py2app
  on macOS and PyInstaller on Windows/Linux. The other four choices (signing,
  Linux artifact, scope, identity) have defaults in §12 and can be corrected
  later.

---

## 1. Why this is a real project, not just packaging

Today the project is a developer tool: create a venv, run `mini-search serve`,
open a browser. That is fine for the person who built it and wrong for an
evaluator who has three operating systems, no Python, and five minutes.

The app version has a different job:

> Double-click MiniSearch, choose a folder of notes, and get ranked, explainable
> results without a terminal, a browser tab, or a network connection.

The search behaviour stays the same. What changes is everything around it:

| Concern | Browser tool today | Desktop app target |
| --- | --- | --- |
| Launch | `mini-search serve` in a terminal | double-click / Start menu / app grid |
| Runtime | user's Python + browser | frozen runtime + native window |
| Folder choice | type an absolute path | native folder picker + recent folders |
| Data | `.index/` relative to the working directory | per-user application data directory |
| Port | fixed `127.0.0.1:8000` | ephemeral loopback port |
| API access | open on localhost | per-launch session token |
| Updates | `git pull` | manual download for v1; updater later |
| Failure | terminal traceback | dialog + log file + copyable diagnostics |

Packaging is not "polish at the end": it changes startup, data location,
security, error handling and the demo. It belongs in the design.

### 1.1 Who it is for

1. **The evaluator** — non-technical, on a clean Mac/Windows/Ubuntu machine,
   wants to install, index the demo folder, run three queries and see the
   score explanation.
2. **The note keeper** — has 50–5,000 `.txt`/`.md` notes, wants local search,
   does not want an account, a cloud, or an index they cannot inspect.
3. **The presenter** — needs a repeatable three-minute demo that survives a
   projector, a fresh laptop, and no internet.

### 1.2 Goals

- Install and first search in under two minutes on each OS.
- No Python, terminal, admin rights (Windows), or network required at runtime.
- Double-clicking the app never shows a blank window or a traceback.
- The demo corpus indexes with live skipped-file counts and a one-click reset.
- The ranking panel explains the top hit with real tf/df/IDF numbers.
- Notes are never modified; the index lives in a per-user directory.
- The build is reproducible from a tagged commit with checksums.

### 1.3 Non-goals (for this submission)

- A new search algorithm, semantic embeddings, or a ranking rewrite.
- PDF/DOCX/EPUB/OCR ingestion (possible post-submission; see P2).
- Multi-folder libraries, tags, backlinks, cloud sync, accounts, telemetry.
- Mobile apps, app-store distribution, auto-update, tray/global hotkey.
- Rewriting the zero-build frontend in React/Vue/Svelte.

### 1.4 Anti-goals — what would make it a failure

- The macOS app is blocked by Gatekeeper and the README does not say why.
- The Linux app opens a blank window because WebKitGTK is missing or broken.
- Windows Defender flags the executable and the user gives up.
- The app writes its database inside the read-only application bundle.
- The evaluator has to install Python or run a command.
- The demo needs a network, a model download, or a specific port.
- The app looks like a browser tab with no menu, icon or About box.
- An update or reinstall silently destroys the index.
- The app logs the user's search queries or indexes files outside the chosen
  folder through symlinks.

---

## 2. Assumptions (correct these before planning)

- **Time:** assume roughly 1–2 weeks of part-time work. If the deadline is
  under three days, use the portable-build minimum in section 9 and skip
  installers/signing.
- **Team:** one developer, already familiar with the codebase.
- **Budget:** no paid Apple Developer or Windows code-signing certificate. If
  one exists, notarization/Authenticode becomes a P1 instead of a P2.
- **Targets:** macOS 13+ (arm64 and x86_64), Windows 10/11 x64, Ubuntu
  22.04/24.04 x86_64. ARM64 Windows and other Linux distributions are
  best-effort.
- **Users:** evaluators may have no Python and no developer tools. They will
  double-click the artifact.
- **Product:** local-first, offline at runtime, no accounts, no telemetry.
- **Stack:** keep Python 3.10+, FastAPI/uvicorn, SQLite FTS5, the zero-build
  HTML/CSS/JS UI, and the existing 138-test suite.
- **Distribution:** a GitHub Release with downloadable artifacts is enough;
  app stores are out of scope.

If any assumption is wrong, the plan changes most in phases 4–6 (signing,
installers, release), not in the engine.

---

## 3. What the current code already gives us — and what blocks packaging

### Assets

- `create_app(engine)` is a clean seam: the API can be built around the real
  engine or the mock, and tests already use `TestClient`.
- The frontend is plain static files with relative `fetch()` calls; no build
  step, no CDN, no framework.
- The engine is a single façade (`MiniSearchEngine`) over one SQLite file; the
  CLI and API share it.
- The 138-test suite, deterministic demo corpus, benchmark script and slide
  deck already exist.
- All runtime dependencies have wheels: `pydantic-core`, `rapidfuzz`,
  `watchdog`, `charset-normalizer`, `uvicorn`. No compiler is needed on the
  user's machine.
- `MINI_SEARCH_FRONTEND` and `MINI_SEARCH_DB` environment hooks already exist,
  which makes a desktop launcher possible without invasive changes.

### Concrete blockers

| # | Where | Problem | Fix (after approval) |
| --- | --- | --- | --- |
| 1 | `api.py:40-42` | `FRONTEND_DIR` is computed from `__file__.parents[2]`; a frozen or non-editable install has a different layout | move the frontend to `src/search_engine/web/` and resolve it with `importlib.resources`; keep the env override |
| 2 | `engine.py:58`, `cli.py:26` | default DB is `.index/mini_search.db` relative to the process working directory | desktop passes a `platformdirs` user-data path; CLI keeps its default for development |
| 3 | `cli.py:257,328` | server is started with `uvicorn.run(..., port=8000)`, blocking the main thread | `desktop_server.py` runs uvicorn on a pre-bound loopback socket in a daemon thread; the webview owns the main thread |
| 4 | `api.py` | no authentication; any local page/process can call the API | per-launch session cookie/token, host allowlist, CSP, no CORS |
| 5 | `pyproject.toml:24-25` | only the CLI entry point exists | add `minisearch-desktop = "search_engine.desktop:main"` and a `desktop` extra |
| 6 | `frontend/` | outside the Python package; a wheel/non-editable install has no UI | package it as `search_engine/web/` data; include it in py2app/PyInstaller |
| 7 | repo root | no icons, bundle metadata, packaging specs, installers or CI | `packaging/` tree and a build workflow |
| 8 | `frontend/app.js:109` | last folder is only in `localStorage` | keep as a cache, but persist app settings in the user config directory; `/api/stats` is the source of truth for the indexed folder |
| 9 | `tests/test_engine.py:186`, `test_ingestion.py:100` | `os.geteuid()` does not exist on Windows; `chmod` and symlink tests are POSIX-only | platform-aware skip helpers; Windows CI leg |
| 10 | `tests/test_demo_corpus.py` | asserts 5 skipped including chmod-000 and broken symlink | count/reasons adapt per OS; generate the strongest cases the OS supports |
| 11 | no `LICENSE` file | `pyproject.toml` says MIT but the repo has no license text | add MIT `LICENSE` and `THIRD_PARTY_NOTICES.md` |
| 12 | `ingestion.py:_read_file` | a valid file symlink inside the folder is opened even if its target is outside the root | skip file symlinks by default (new skip reason) or require `resolve()` to stay under `folder`; add a test |
| 13 | `api.py` search handler | on failure it logs the raw query with `logger.exception("Search failed for query %r", q)`; uvicorn access logs include query strings | disable access logs in desktop mode; log a hash/length, never query text |
| 14 | `frontend/index.html:12,34` | favicon is a `data:` URI; `/docs` opens a new tab without the session cookie | CSP allows `img-src 'self' data:`; hide the docs link in desktop mode or open a tokenized child window |
| 15 | `frontend/app.js:479` | always requests `limit=20`; API supports `offset` but the UI has no "Load more" | add pagination state and a Load more button (P1) |
| 16 | `frontend/index.html:152`, `tests/test_api.py:132` | the page and test pin `/static/app.js`; the module split changes that path | update both to `/static/js/app.js`; assert the entry module in the page test |
| 17 | `tests/test_demo_corpus.py:5` | imports `scripts.generate_demo_corpus`; moving the generator breaks the test | keep a thin `scripts/generate_demo_corpus.py` wrapper over `search_engine.demo` (same CLI/API) or update the test import |
| 18 | PyInstaller spec | package data alone does not create `_MEIPASS/web` | spec `datas=collect_data_files("search_engine")` or `--add-data "src/search_engine/web:web"`; self-test asserts the files |

None of these require touching the ranking, parser, snippets or ingestion
logic. They are shell, resource, lifecycle and presentation work.

**The frontend move is important.** py2app explicitly does not work with
editable installs, so the macOS build needs a normal install. A normal install
of the current package cannot find `frontend/` at `parents[2]`. Moving the
three files into `src/search_engine/web/` and shipping them as package data
makes editable, wheel, py2app and PyInstaller installs agree. It is a file
move plus a resolver, not a frontend rewrite.

---

## 4. Packaging options

### 4.1 Comparison

Scored for this project, not in general.

| Option | Native feel | Linux reliability | Installers / signing | Build cost | Size | Python fit | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **pywebview shell + py2app (macOS) + PyInstaller (Win/Linux)** | High | High with bundled Qt; medium with GTK | DMG + Inno + AppImage/deb; signing optional | Medium (two packagers) | 60–90 MB mac/win lite, 200–280 MB Linux Qt, 250–350 MB Windows offline | Excellent | **Recommended** |
| pywebview + PyInstaller on all three | High | High with Qt | Same | Medium | Same | Excellent | macOS fallback only, against the official guide |
| pywebview GTK on Linux only | High | Medium: needs WebKitGTK; 2.52 + NVIDIA blank-window issue | `.deb` with system dependency | Medium | 40–70 MB | Excellent | Fallback `.deb` |
| **Tauri 2 + PyInstaller sidecar** | Highest (menus, tray, updater) | Medium: needs WebKitGTK 4.1 | Excellent | High (Rust + Node + sidecar) | 15–40 MB shell + sidecar | Good | **Stretch** |
| Briefcase + Toga WebView | High | Low for a portable AppImage; WebKit2/Qt subprocess constraints | Excellent | Low–medium | 40–80 MB | Excellent | Rejected for a 3-OS submission |
| Electron + PyInstaller sidecar | High | Highest (bundles Chromium) | Good | Medium–high | 180–300 MB | Good | Only if webviews fail |
| Nuitka + pywebview | High | Same as pywebview | Same | High (compiler per OS) | Similar | Good | Not worth it |
| PWA / CLI in browser | Low (a tab) | High | None | Low | Tiny | Excellent | Does not meet "app" |

### 4.2 Recommendation and why

**Use a pywebview shell. Build the macOS `.app` with py2app and the Windows
and Linux builds with PyInstaller. On Linux, use `pywebview[pyside6]` (LGPL)
and bundle Qt WebEngine.**

Why this is the risk-adjusted best:

1. **It follows each platform's supported packager.** pywebview's freezing
   guide says py2app on macOS and PyInstaller on Windows/Linux. py2app is
   macOS-native and handles `.app`/`Info.plist`/Cocoa resources; PyInstaller is
   the mature onedir packager for the other two. That is one language and two
   platform packagers, not one build tool.
2. **pywebview is designed for this.** It provides a native window, file
   dialogs, menus, a JavaScript bridge and documented freezing support.
3. **Linux becomes self-contained with Qt.** The GTK backend depends on the
   user's WebKitGTK, and pywebview issue #1875 documents blank windows with
   WebKitGTK 2.52 + NVIDIA on Ubuntu 24.04. Bundling Qt WebEngine removes that
   class of failure, at the cost of installer size.
4. **The artifacts are recognizable.** A `.app` inside a DMG, an Inno Setup
   `.exe`, an AppImage and a `.deb` are all "apps" to an evaluator. No Python
   installation, no terminal.
5. **The escape hatch is cheap.** If a platform-specific webview problem
   appears, the same server can be wrapped by Tauri or Electron later; the
   engine and UI do not change.

### 4.3 Why not the obvious alternatives

- **Briefcase + Toga** is the most "official" Python-native route, but it loses
  on Linux. Toga's WebView now documents Linux (GTK) and Linux (Qt) backends;
  its Linux system requirements still list WebKit2, and Briefcase's
  AppImage documentation says WebKit2 apps cannot be deployed as AppImages
  because WebKit2's subprocess model is incompatible. A Toga Qt build might
  sidestep WebKit2, but Briefcase/AppImage would still need a compatible
  subprocess story, and Flatpak/portal work for arbitrary folder indexing is a
  separate project. For a three-OS submission, this is more risk than pywebview.
- **Tauri 2 + sidecar** produces the best product: small shell, native menus,
  tray, updater, strong security. It also requires Rust, the Tauri CLI,
  WebKitGTK dev libraries on Linux, a PyInstaller sidecar and sidecar
  lifecycle code. That is a 2–4 day detour unless the team already knows
  Tauri. Keep it as the stretch if time remains.
- **Electron** guarantees rendering but bundles Chromium, doubles the runtime
  and makes a 200 MB+ app for a local text search tool. Not justified.
- **Nuitka** may improve startup and protect bytecode, but adds compilers and
  longer CI builds for no rubric benefit.
- **A PWA or a browser tab** is not an app and still needs a server.

### 4.4 Decisions

Shell pywebview; py2app on macOS; PyInstaller on Windows/Linux; bundled Qt on
Linux; no-install artifacts first, installers second; WebView2 Fixed Version
for offline Windows; unsigned unless certificates exist; no auto-update. §12
holds the defaults for the remaining choices.

---

## 5. Desktop architecture

### 5.1 Shape

```
┌──────────────────────── MiniSearch.app / .exe / .AppImage ────────────────────────┐
│                                                                                  │
│  pywebview window (WKWebView / WebView2 / Qt WebEngine)                          │
│        │  same-origin HTTP + session cookie                                      │
│        ▼                                                                         │
│  FastAPI on 127.0.0.1:<ephemeral>  ──►  MiniSearchEngine  ──►  SQLite (user data) │
│        ▲                                      │                                  │
│        │                                      └──► watchdog observer (folder)    │
│  desktop.py: composition root, window, menu, lifecycle                           │
│  desktop_api.py: folder picker, open/reveal, app info, logs                      │
│                                                                                  │
└──────────────────────────────────────────────────────────────────────────────────┘
```

The server stays. It is not a demo scaffold to be replaced by IPC: it is the
same API the CLI and tests use, it serves the static UI, and it keeps the
frontend's HTTP contract. The desktop layer only owns the process and the
window. The frontend changes are **additive** — no framework, no bundler, no
build step.

**Frontend structure.** Before adding onboarding, pagination, filters and the
bridge, split the 823-line `app.js` into zero-build ES modules served from
`/static/js/`: `app.js` (entry/bootstrap), `api.js`, `state.js`, `search.js`,
`results.js`, `onboarding.js`, `desktop-bridge.js`, `drawer.js`, `modal.js`.
Keep a single `<script type="module" src="/static/js/app.js">` in `index.html`;
`tests/test_api.py:132` moves its static assertion to that path. The 1,482-line
`styles.css` is deliberately not split in this pass; if dark mode/filters add
more, extract variables/base/components, but do not block packaging on a CSS
refactor. This is a mechanical refactor covered by browser E2E, not a UI
rewrite.

### 5.2 Process and lifecycle

- **Main thread:** pywebview event loop.
- **Server thread:** `uvicorn.Server(Config(app, log_config=None,
  access_log=False))` running on a socket bound to `127.0.0.1` with port `0`.
  Pass the socket to `Server.run(sockets=[sock])` so the actual port is known
  before the window loads.
- **Watcher thread:** existing `FolderWatcher`; started only if the user
  enables watching or the last session had it enabled.
- **Startup order:** load settings → create user-data dirs → open engine →
  start server → poll `/api/health` with a timeout → create window → load URL.
- **Shutdown order:** window closed → stop watcher → `server.should_exit =
  True` → join server thread with timeout → SQLite WAL checkpoint → exit.
- **Single instance:** a lock file in the user data directory. A second launch
  shows "MiniSearch is already running" and exits. Focusing the existing
  window is a stretch; a local socket can do it later.
- **Crash path:** write a log, show a native error dialog, offer "Open log" and
  "Copy diagnostics"; never leave a zombie uvicorn.

Proposed modules (small, testable, no god object):

| Module | Responsibility |
| --- | --- |
| `desktop.py` | composition root; parse args, call the others, own the window |
| `desktop_server.py` | bind socket, start/stop uvicorn, health wait |
| `desktop_api.py` | JS bridge: picker, open/reveal, app info, open logs |
| `settings.py` | atomic, versioned settings in the user config dir |
| `resources.py` | resolve web assets in editable, wheel, py2app, PyInstaller modes |
| `single_instance.py` | lock file and stale-lock handling |
| `logging_setup.py` | rotating file log, no query/content logging |
| `demo.py` | generate the sample corpus on first run, per-OS edge cases |

**Resource resolution contract.** `resources.py` returns the web root in this
order:

1. `MINI_SEARCH_FRONTEND` if set and valid.
2. py2app: `Path(os.environ["RESOURCEPATH"]) / "web"` when
   `sys.frozen == "macosx_app"`.
3. PyInstaller: `Path(sys._MEIPASS) / "web"`.
4. Installed/editable: `Path(__file__).resolve().parent / "web"`, or
   `importlib.resources.files("search_engine") / "web"`.

`web` is a data directory, not a Python package; do not call
`files("search_engine.web")`. py2app's `data_files` must map to `("web", ...)`
and `("web/js", ...)`, not `tree("src/search_engine/web")`, or the files land
under `Contents/Resources/src/search_engine/web`. The PyInstaller spec must add
`datas=collect_data_files("search_engine")` (or `--add-data
"src/search_engine/web:web"`); package data alone does not create
`_MEIPASS/web`. `--self-test` asserts `index.html`, `styles.css` and
`js/app.js` exist and `GET /` returns 200.

### 5.3 Local server security

The current API is unauthenticated on loopback. For a desktop app that is not
acceptable: any local process or web page can probe it.

- Bind **only** `127.0.0.1`, never `0.0.0.0`.
- Generate a random session token per launch.
- On `GET /`, set an `HttpOnly`, `SameSite=Strict` session cookie. The HTML and
  JS are same-origin, so `fetch()` sends it automatically.
- Require the cookie (or an `X-MiniSearch-Token` header for tests/tools) on
  every `/api/*` route except `/api/health` (readiness only).
- Add a host allowlist for `127.0.0.1:<port>` and `localhost:<port>` to blunt
  DNS-rebinding attempts.
- Add `X-Frame-Options: DENY`, `frame-ancestors 'none'`, and a CSP:
  `default-src 'self'; img-src 'self' data:; style-src 'self'
  'unsafe-inline'; script-src 'self'; connect-src 'self'`. The favicon is a
  `data:` URI, so `img-src` must allow it.
- Hide the topbar "API docs" link in desktop mode; `/docs` in a new tab has no
  session cookie. In browser/CLI mode it stays.
- FastAPI's default `/docs` loads Swagger UI from a CDN. Self-host those assets
  or disable `/docs` and `/redoc` in the shipped app; a local-first app must
  not depend on a network for its API reference.
- Disable uvicorn access logs and never log query text. Log method, path,
  status, duration; on a search failure log a query hash or length. A query is
  user content, even when the note is local.
- No CORS headers. No telemetry. No external assets.
- Never navigate the window to a remote origin. Intercept new-window/navigation
  requests and open `http(s)` links in the system browser. pywebview exposes
  the JS API to whatever page it loads; a remote page must never get the
  bridge.
- Verify the native bridge under the CSP. pywebview injects its bootstrap with
  `run_js`, which is intended to work with a strict `script-src`; if a backend
  blocks it, allow only the local bootstrap (nonce/hash), never remote scripts.
- `create_app(engine, *, auth_token: str | None = None, allowed_hosts=None)`
  can keep the token optional for tests and the CLI, and required in desktop
  mode. Existing tests stay valid.

### 5.4 Data, resources and settings

| Thing | Location | Notes |
| --- | --- | --- |
| Index DB | `platformdirs.user_data_dir("MiniSearch")/index.db` | never inside the app bundle |
| Settings | `user_config_dir("MiniSearch")/settings.json` | last folder, recent folders, watcher, window size, theme |
| Logs | `user_log_dir("MiniSearch")/minisearch.log` | rotating, no query or note content |
| Cache/temp | `user_cache_dir("MiniSearch")` | export temp later |
| Sample corpus | `user_data_dir("MiniSearch")/sample_notes` | generated on first run |
| Bundled web assets | `search_engine/web/` package data | read-only |

On Windows this is `%LOCALAPPDATA%\MiniSearch`; on macOS
`~/Library/Application Support/MiniSearch`; on Linux `~/.local/share/MiniSearch`.
`platformdirs` handles all three.

**State ownership:** the engine/API is the source of truth for the indexed
folder and watcher state (`/api/stats`, `/api/watcher`). `settings.json` only
remembers the last folder for startup, a short recent-folders list (history,
not state), and the window/theme preferences.
`localStorage` remains a browser-only cache for the folder input. On startup,
the desktop reads settings, opens the DB, and lets `/api/stats` decide what is
actually indexed. This removes the four-way ambiguity between DB,
`localStorage`, settings and the input field.

Add a `meta` schema version and a startup migration step. Before migrating,
copy `index.db` to `index.db.bak`; if the DB is corrupt, rename it aside, show
a warning, and offer "Rebuild index". Losing a rebuildable index is acceptable;
losing the notes is not (the app never writes to the notes folder).

### 5.5 Native integration and the JS bridge

- **Folder picker:** `window.create_file_dialog(webview.FOLDER_DIALOG)` exposed
  through `js_api.pick_folder()`. The text input stays as a fallback for the
  browser/CLI.
- **Drag and drop:** pywebview exposes dropped file paths; add "drop a folder
  to index" and validate it is a directory.
- **Menu:** Open Folder…, Re-index, Watch Folder (checkable), Open Index
  Folder, Keyboard Shortcuts, Copy Diagnostics, About, Quit. macOS uses the app
  menu; Windows/Linux use File/Help.
- **Window:** title "MiniSearch", 1200×800 default, minimum 900×600, remembered
  size/position, high-DPI aware.
- **About:** name, version, commit, Python/SQLite versions, license, third-party
  notices, links to the local docs.
- **Open containing folder / open in editor:** from a result card. The desktop
  bridge validates that the path is under the indexed folder before opening.
  In browser mode these actions are hidden (a browser cannot open local files).
- **Tray/global hotkey:** defer. pywebview's tray support is limited; Tauri is
  the clean route if this becomes a requirement.

The bridge is a small, explicit contract with browser fallbacks:

| Bridge method | Returns | Browser fallback |
| --- | --- | --- |
| `pick_folder()` | path or null | focus the text input |
| `open_path(doc_id)` | bool | hide "Open in editor" |
| `reveal_path(doc_id)` | bool | hide "Show in folder" |
| `get_app_info()` | version, OS, arch, frozen, data/log paths | hide About extras; server version only |
| `open_logs()` | bool | hide |
| `restart_index()` | stats | call `/api/index` with the current folder |
| `is_desktop` (property) | bool | false |

Do not pass raw arbitrary paths from JS to `open_path`; pass a document id and
resolve it server-side, then verify it is inside the indexed root.

### 5.6 Error handling at the app boundary

The engine already handles bad files and bad queries. The desktop layer needs
its own visible failures:

| Failure | User sees | Recovery |
| --- | --- | --- |
| Port/socket cannot bind | native dialog | retry with a new ephemeral port |
| Server thread dies | dialog + log path | restart server; if it repeats, open log |
| SQLite DB locked/corrupt | dialog | rebuild index (with confirmation) |
| Selected folder not readable | inline message in the app | choose another folder |
| WebView missing (Linux) | native message naming the package | install WebKit/Qt or use the CLI |
| Indexing exception | toast + log | index remains at last good scan |
| App killed mid-index | next launch detects WAL/backup | normal SQLite recovery; report |
| Permission denied on user data | dialog with path | choose a writable data dir via env |

"Copy diagnostics" produces a short text block: version, OS, arch, frozen mode,
data paths, port, index stats, last 50 log lines. No note content or queries.

---

## 6. Per-OS packaging and release

### 6.1 Artifact matrix

| OS | Build | Artifact(s) | Runtime dependency | Unsigned behaviour | Size estimate |
| --- | --- | --- | --- | --- | --- |
| macOS 13+ arm64 / x86_64 | **py2app** on matching runner | `.app` inside `.dmg` (+ no-install ZIP) | WKWebView (system) | Gatekeeper quarantine; right-click Open or `xattr -dr com.apple.quarantine` | 60–90 MB |
| Windows 10/11 x64 | PyInstaller `--onedir --windowed` + Inno Setup | per-user `.exe` with WebView2 Fixed Version (+ lite ZIP) | WebView2 bundled offline | SmartScreen "More info → Run anyway" | 250–350 MB offline; 60–90 MB lite |
| Ubuntu 22.04/24.04 x86_64 | PyInstaller `--onedir` + `pywebview[pyside6]` + dpkg-deb + appimagetool | `.deb` (primary), `.AppImage` (portable) | Qt bundled; core X11 libs | `.deb` installs from the software center; AppImage needs `chmod +x` or `--appimage-extract-and-run` | 200–280 MB |

Sizes are estimates; measure the first build and put the real numbers in the
README. `--onedir` is deliberate: it starts faster than `--onefile`, avoids the
onefile extraction directory, and is much less likely to trigger antivirus
false positives.

### 6.2 macOS specifics

- Use **py2app**, per pywebview's freezing guide. Do not make PyInstaller the
  default on macOS; if the team wants it, time-box a spike and prove the
  WKWebView/resource story first.
- Build each architecture on its own runner: `macos-15` (arm64) and
  `macos-15-intel` (x86_64). `macos-13` was retired on 2025-12-04 and
  `macos-14` on 2026-11-02; do not use them. The Intel label is available
  until roughly August 2027.
- Set `MACOSX_DEPLOYMENT_TARGET=13.0` and `LSMinimumSystemVersion=13.0` so a
  build made on a macOS 15 runner still runs on macOS 13. Test on 13/14/15.
- py2app **does not work with editable installs**. Build in a fresh venv with
  `pip install ".[dev,desktop]"`, not `pip install -e .`.
- `packaging/macos/setup.py`:
  - `app=["packaging/macos/MiniSearch.py"]`, a two-line launcher that imports
    `search_engine.desktop.main`; name the launcher `MiniSearch.py` so the
    bundle is `MiniSearch.app`, and do not point py2app at a package module;
  - `data_files=[("web", root_files), ("web/js", js_files)]` so the assets
    land in `Contents/Resources/web`, not under a copied `src/` path;
  - `options={"py2app": {"argv_emulation": False, "strip": True,
    "includes": ["WebKit", "Foundation", "webview"], "packages":
    ["search_engine"], "iconfile": "packaging/icons/minisearch.icns",
    "plist": {...}}}`;
  - `plist` with `CFBundleIdentifier`, `CFBundleName`,
    `CFBundleShortVersionString`, `CFBundleVersion`, `LSMinimumSystemVersion`,
    `NSHighResolutionCapable`, `LSApplicationCategoryType`, and
    `NSAppTransportSecurity: {NSAllowsLocalNetworking: true}`. The app loads
    `http://127.0.0.1:<port>` in WKWebView; the loopback carve-out is cheap
    insurance against a blank page on a future macOS, and must be tested on
    13/14/15.
- py2app puts data under `Contents/Resources`; `resources.py` must handle
  `sys.frozen == "macosx_app"`/`RESOURCEPATH` as well as `_MEIPASS` and package
  data.
- Add a `desktop` extra with `pywebview`, `platformdirs`, `py2app` (macOS),
  `PyInstaller` (Windows/Linux) and `pywebview[pyside6]` (Linux, LGPL). Add
  `web/*.html`, `web/*.css`, `web/*.js` and `web/js/*.js` to
  `[tool.setuptools.package-data]` so a normal install carries the UI.
- Create the DMG with `create-dmg` or `hdiutil`; include an `Applications`
  symlink and a short install note.
- **Signing:** the toolchain ad-hoc signs Mach-O binaries, but that is not a
  Developer ID signature and does not remove the quarantine warning. With a
  certificate: sign the app, enable hardened runtime, add minimal entitlements,
  notarize with `notarytool`, staple. Without one: right-click → Open and the
  `xattr` command in the README.
- App translocation: tell users to move the app to `/Applications` before
  first launch.

### 6.3 Windows specifics

- Per-user install in `%LOCALAPPDATA%\Programs\MiniSearch` avoids UAC and is
  friendlier for a demo. Inno Setup creates Start Menu and optional Desktop
  shortcuts and a proper uninstaller.
- **WebView2:** Windows 11 includes the Evergreen runtime. Windows 10 1803+
  with the November 2022 update usually has it, but a clean/air-gapped or
  managed machine may not. For the submitted app, bundle the **Fixed Version**
  runtime (over 250 MB uncompressed) under `runtime/webview2` and set
  `WEBVIEW2_BROWSER_EXECUTABLE_FOLDER` before `webview.start()`. This is
  per-app, needs no admin, and works offline. Verify it in a clean Windows 10
  VM; if pywebview's loader ignores the variable, fall back to the Evergreen
  offline installer and document the elevation.
- Keep a **lite ZIP** for Windows 11 machines that already have WebView2; it
  detects the runtime and shows a clear message if missing.
- Add an application manifest with long-path awareness and high-DPI settings.
  Test paths with spaces, Unicode, and >260 characters.
- Antivirus/SmartScreen: onedir, version info, icon, no packer, and signing if
  available. Document the "More info → Run anyway" path.
- Do not register file associations in v1.

### 6.4 Linux specifics

- Use the **Qt backend** (`pywebview[pyside6]`, LGPL) so the app does not
  depend on a particular distro's WebKitGTK. Qt WebEngine is bundled by
  PyInstaller; verify `QtWebEngineProcess`, resources and locales are present.
- Avoid PyQt6 unless the app is GPL-compatible; PySide6 is the LGPL route.
- Ship **`.deb` as the primary double-click install** (desktop entry, icon,
  uninstall) and **AppImage as the portable fallback** (needs `chmod +x`; use
  `--appimage-extract-and-run` if FUSE is missing).
- Test on clean Ubuntu 22.04 and 24.04 VMs under both X11 and Wayland. The
  known GTK/WebKitGTK 2.52 + NVIDIA blank-window issue is avoided by Qt, but
  Qt has its own GPU/sandbox quirks; test a software-rendering fallback.
- `.desktop` file: `Name=MiniSearch`, `Exec=...`, `Icon=minisearch`,
  `Categories=Utility;Office;`, `Terminal=false`.
- Do not ship a Flatpak or Snap in v1: sandbox/portal work for arbitrary folder
  indexing is a separate project.
- `libfuse2` is not universal; document the AppImage fallback.
- Test `libxcb-cursor0`, `libxkbcommon-x11-0`, `libnss3` and `libasound2` on a
  clean VM; bundle what PyInstaller misses and declare the rest in the `.deb`.
- `ubuntu-22.04` is the build runner for older glibc; test the artifact on
  24.04 as well. The runner is available through roughly April 2027.

### 6.5 CI and releases

```yaml
# .github/workflows/build-desktop.yml (sketch; see the build-proof gate below)
name: build-desktop
on: [push, pull_request]
jobs:
  build:
    strategy:
      fail-fast: false
      matrix:
        include:
          - os: macos-15        # arm64
            artifact: macos-arm64
          - os: macos-15-intel  # x86_64, available until ~Aug 2027
            artifact: macos-x64
          - os: windows-2022
            artifact: windows-x64
          - os: ubuntu-22.04
            artifact: linux-x64
    runs-on: ${{ matrix.os }}
    env:
      MACOSX_DEPLOYMENT_TARGET: "13.0"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m pip install --upgrade pip
      - run: python -m pip install ".[dev,desktop]"
      - run: python -m pytest -q
      - name: Build macOS app
        if: runner.os == 'macOS'
        run: |
          python packaging/macos/setup.py py2app
          dist/MiniSearch.app/Contents/MacOS/MiniSearch --self-test
      - name: Install packagers
        if: runner.os == 'Windows'
        run: choco install innosetup --no-progress -y
      - name: Build Windows/Linux onedir
        if: runner.os != 'macOS'
        run: pyinstaller packaging/minisearch.spec
      - name: Windows installer
        if: runner.os == 'Windows'
        run: iscc packaging/windows/minisearch.iss
      - name: Linux AppDir
        if: runner.os == 'Linux'
        run: packaging/linux/build_appdir.sh
      - name: Linux packages
        if: runner.os == 'Linux'
        run: |
          dpkg-deb --build packaging/linux/minisearch
          appimagetool packaging/linux/AppDir dist/MiniSearch.AppImage
      - run: dist/MiniSearch/MiniSearch.exe --self-test
        if: runner.os == 'Windows'
      - run: dist/MiniSearch/MiniSearch --self-test
        if: runner.os == 'Linux'
```

- **Build-proof gate (do this before porting the app):** after approval,
  first build a minimal py2app + FastAPI + static-web-asset app on macOS and a
  minimal Windows build with `WEBVIEW2_BROWSER_EXECUTABLE_FOLDER` pointing at
  the Fixed Version runtime. Run `--self-test` and open the window on each.
  If either spike fails, stop and reassess before phase 3. This document is a
  plan, not evidence that the artifacts build; do not claim all-OS support
  until both spikes pass.
- PyInstaller cannot cross-compile; build each OS on its own runner.
- py2app cannot build on non-macOS; keep the macOS leg separate.
- Use a non-editable install on every leg (especially macOS), and include the
  frontend as package data so tests and the frozen app resolve it the same way.
- `packaging/linux/build_appdir.sh` creates the AppDir (`AppRun`, `.desktop`,
  icon, onedir copy); the CI sketch calls that contract. Install Inno Setup and
  appimagetool on the relevant runners; use `--appimage-extract-and-run` if
  FUSE is unavailable in CI.
- Cache pip; the builds are a few minutes per leg.
- Add a tag-triggered release job that attaches artifacts and
  `SHA256SUMS.txt`.
- Signing secrets live only in the release environment; pull-request builds are
  unsigned and still run the self-test.
- Artifacts include `README-INSTALL.txt` with OS-specific unsigned launch
  steps. A user who downloads a ZIP should not need the repository.

### 6.6 Signing and notarization (optional, budget-dependent)

- **macOS:** Apple Developer Program (annual fee), Developer ID Application
  certificate, hardened runtime, `notarytool`, staple. This is the only way to
  remove the Gatekeeper warning entirely.
- **Windows:** an OV/EV code-signing certificate (private key now typically on
  a hardware token or cloud HSM), `signtool`. SmartScreen reputation still
  takes time; a fresh certificate is not instant trust.
- **Linux:** no OS gatekeeper; publish SHA-256 checksums and optionally a GPG
  signature.
- For the submission, unsigned builds + explicit instructions are acceptable.
  Do not let a signing blocker delay the working app.

---

## 7. What else can make the project better

The engine is already stronger than a typical "mini search engine" submission:
positive-IDF BM25, positional phrases, visible skip reasons, HTML-safe
snippets, typo recovery, watcher, 138 tests. The next gains are in how obvious
that quality is to an evaluator and how good the app feels.

### 7.1 P0 — make it a credible app (do first)

| Idea | Why it matters | Effort | Risk |
| --- | --- | --- | --- |
| Desktop shell + portable builds | Without it there is no app | M | M |
| Package frontend as `search_engine/web/` | Makes wheel, py2app and PyInstaller agree | S | L |
| Split `app.js` into zero-build ES modules | Keeps onboarding/pagination/bridge changes reviewable | S | L |
| Folder picker, recent folders, drag-and-drop | Removes the scariest input (an absolute path) | S | L |
| First-run onboarding + **Demo Lab** | Evaluator gets a successful index in one click | M | L |
| App chrome: icon, About, menus, version, single instance | Makes it feel finished, not a script | M | L |
| Per-user data dirs + migrations/backup | Correct on macOS/Windows; prevents data loss | S | L |
| Session token + host allowlist + CSP | Local app security; cheap to do now | S | L |
| Query-safe logging + symlink policy | Privacy and "only this folder" guarantee | S | L |
| Diagnostics: log file, copy report, folder health | Turns failures into a demo of error handling | S | L |
| Cross-platform test fixes + Windows CI | The current tests cannot even import on Windows | S | L |
| LICENSE + third-party notices | Distribution hygiene; PySide6 is LGPL | S | L |
| INSTALL/README per OS + screenshots | The evaluator reads this before clicking | S | L |

**Demo Lab** in detail: a first-run card with two buttons — *Choose a folder*
and *Try the sample notes*. Move/extend the generator into
`search_engine/demo.py` so the frozen app can create the messy corpus in the
user data directory without the repo's `scripts/`. The sample path indexes it
and shows a banner with **live counts**: "31 notes indexed · N intentionally
skipped · open Folder Health". A "Reset demo" action regenerates and
reindexes the sample folder. The app has one index: loading the demo replaces
the current folder's index (the notes themselves are untouched), and the UI
says so before switching. On Windows, generate the edge cases the OS supports
at runtime; do not ship a ZIP with POSIX modes. Never hardcode "5 skipped" —
chmod and symlink semantics differ by OS.

Keep `scripts/generate_demo_corpus.py` as a thin wrapper over
`search_engine.demo` (same CLI and exported functions) or update
`tests/test_demo_corpus.py`; do not leave the test importing a deleted module.

| From | Action | To |
| --- | --- | --- |
| fresh, no index | *Try the sample notes* | sample indexing → sample indexed |
| sample indexed | choose another folder | confirm replacement → user indexing → user indexed |
| user indexed | choose another folder | confirm replacement → user indexing → user indexed |
| sample indexed | *Reset demo* | regenerate → sample indexed |

### 7.2 P1 — rubric and demo wins

| Idea | Why it matters | Effort | Risk |
| --- | --- | --- | --- |
| **Ranking Lab** (k1/b sliders per query) | The best viva demo: change the formula and watch ranking move, with the same evidence table | M | M |
| **Explainability 2.0**: compare top 2, copy ranking report, formula tooltip | Makes the unique selling point obvious in 10 seconds | S–M | L |
| **Filters and sort**: `ext:`, `path:`, `after:`, sort by date/name | Real note folders are not flat; cheap query power | M | L |
| **Pagination / Load more** | The API already supports `offset`; the UI stops at 20 hits | S | L |
| **Open in editor / show in folder** | Acting on a result is core to a note-search app | S | L |
| **Search history + saved searches** | Reopening the app feels like a tool, not a demo | S | L |
| **Keyboard-first flow**: `/`, `Cmd/Ctrl+K`, `j/k`, Enter, `?` overlay | Matches Spotlight/Obsidian expectations; accessibility | S | L |
| **Dark mode + accessibility pass** | Reviewers notice; low risk with CSS variables | M | L |
| **Export result/report** (Markdown/JSON/CSV) | Evidence for the viva; easy to implement | S | L |
| **"More like this"** using top TF-IDF terms | A differentiator with no model download | S–M | M |
| **Indexing progress** for large folders | 2,000 notes take ~13 s; 10,000 would feel frozen | M | M |

**Ranking Lab** deserves a note. The engine already returns `tf`, `df`, `IDF`,
`bm25_score`, `phrase_boost` and `title_boost`; adding optional `k1`/`b` query
parameters is a small change. The UI can show two sliders and re-run the query
on release. It turns the ranking formula from a slide into a live experiment.
Keep it in a "Demo/Lab" panel so it does not complicate normal search.

### 7.3 P2 — differentiators, only after the app ships

| Idea | Why it matters | Effort | Risk |
| --- | --- | --- | --- |
| PDF/DOCX/EPUB ingestion | Broadens "notes" beyond text; new dependencies, skip reasons, contracts | M–L | M |
| Multi-folder libraries + ignore rules | Real users have several note roots | M–L | M |
| Hybrid semantic search (local embeddings + RRF) | Bridges synonyms that lexical BM25 misses; a strong "next steps" story | L | H |
| Duplicate/near-duplicate detection | Useful for messy folders; MinHash/SimHash | L | M |
| Tags/wiki-link backlinks | Note-app feel, but a new data model | L | M |
| Tray icon / global hotkey | "Search my notes anywhere" | M | M (Tauri) |
| Auto-update | Professional distribution, but requires signing and a release server | M | H |
| OCR for images | Extends the corpus; heavy dependency | L | H |
| Encrypted index | Privacy at rest | L | M |

Semantic search is the most tempting. It is also the most likely to eat the
remaining time: model choice, download/offline packaging, embedding storage,
fusion, explainability of a combined score, and a new failure surface. The
existing "limitations & next steps" slide already covers it well. Build it
after submission, not before.

### 7.4 Ideas considered and dropped

| Idea | Why dropped |
| --- | --- |
| PyInstaller on macOS as default | Contradicts pywebview's py2app guidance; spike only |
| Flutter/Qt UI rewrite | Throws away a working, accessible web UI |
| Docker | Not a double-clickable desktop app |
| Cloud sync/accounts | Violates local-first, adds privacy and backend scope |
| App Store / Microsoft Store | Sandboxing, review and signing overhead; not needed |
| Mobile app | Out of scope; the responsive web UI is enough if ever needed |

### 7.5 Rubric map for the improvements

| Rubric criterion | Current strength | What the app work adds |
| --- | --- | --- |
| Working functionality | Strong engine + 138 tests | Evaluator can actually run it; demo lab removes setup risk |
| Error handling | Strong reader/parser | Visible startup/data/port failures and recovery |
| Simple, usable UI | Clean zero-build page | Native window, folder picker, onboarding, menus, keyboard, pagination |
| Input & output | Folder path + query syntax | Native picker, filters, export, persistent settings, open/reveal |
| Demo & explanation | Score breakdown + slides | Ranking Lab, compare hits, diagnostics, one-click reset |

### 7.6 Three-minute demo script

| Time | Action | What it proves |
| --- | --- | --- |
| 0:00 | Double-click the installed app; window opens with no terminal | It is an app, not a dev server |
| 0:15 | Click **Try the sample notes**; live "31 indexed · N skipped" banner | First-run success and resilience |
| 0:30 | Search `search ranking`; open the score panel on the top hit | Explainable BM25 with real tf/df/IDF |
| 0:55 | Search `"inverted index"`; show phrase boost vs the word query | Positional phrase handling |
| 1:15 | Search `ranking -bm25`; show the result count and exclusion | Query syntax works |
| 1:35 | Search `recieve`; accept the did-you-mean recovery | Typo tolerance |
| 1:55 | Open **Ranking Lab**, move k1/b, watch the order change | Live ranking experiment, the viva moment |
| 2:25 | Open Folder Health; show a skipped binary and a permission error | Honest error handling |
| 2:40 | Show About/data directory, then quit and relaunch | Native lifecycle and data location |

If the Ranking Lab is not built, show the static score breakdown and the
formula slide at 1:55 instead. Rehearse this on each OS and record a 90-second
backup video. If a live query misbehaves, the backup is the submission safety
net, not a replacement for the working demo.

---

## 8. Testing and acceptance

### 8.1 Test layers

1. **Existing unit/integration suite** (138 tests) stays the core.
2. **Cross-platform test fixes:** skip POSIX-only cases on Windows; add Windows
   CI. The current `os.geteuid` references are an import-time failure on
   Windows, not just a skipped test.
3. **Desktop unit tests:** settings load/save, resource resolution in package,
   py2app and PyInstaller modes, token auth (401 without cookie, 200 with),
   host allowlist, single-instance lock, shutdown idempotence, symlink policy,
   query-redaction logging.
4. **Frozen self-test:** `MiniSearch --self-test` starts the server, checks
   `/api/health`, runs one search, verifies the user data path and exits 0
   without opening a window. Run this in CI on every OS.
5. **GUI smoke:** manual checklist on clean macOS, Windows and Ubuntu VMs:
   double-click, first-run demo, folder picker, search, phrase, exclusion,
   typo, skipped drawer, modal, watcher, open/reveal, About, quit, relaunch.
6. **Browser E2E:** Playwright against `mini-search serve` for the web UI
   behaviour (keeps the zero-build frontend covered).
7. **Performance:** cold start, first search, 2,000-note index time, memory;
   compare to the current README numbers.
8. **Security:** no API response without the session cookie in desktop mode;
   no `0.0.0.0` listener; no external requests; snippet XSS test stays green;
   `/docs` is not reachable without the token in desktop mode; the folder
   picker bridge works under the CSP; remote navigation cannot reach the
   bridge.

### 8.2 Acceptance criteria for "it is an app"

- [ ] Fresh macOS/Windows/Ubuntu VM with no Python opens a window in under two
      minutes.
- [ ] First run offers the sample folder; indexing completes; search returns
      ranked snippets.
- [ ] The folder picker returns a real path and indexes it.
- [ ] Quit stops the server and watcher; relaunch reopens the last folder.
- [ ] The index lives in the user data directory; deleting the app bundle does
      not delete notes or the index.
- [ ] A corrupt/locked DB produces a dialog and a rebuild path, not a crash.
- [ ] A second launch does not start a second server.
- [ ] Ubuntu `.deb` installs and opens from the app grid without a terminal;
      the AppImage opens after the documented `chmod +x` (or extract-and-run).
- [ ] Windows opens offline on a clean Windows 10 VM with no WebView2
      (submitted installer), or the lite ZIP shows a clear prerequisite message.
- [ ] Unsigned-launch instructions are correct on macOS and Windows.
- [ ] `pytest` passes on all three CI legs.
- [ ] `--self-test` passes on every built artifact.
- [ ] A valid file symlink inside the sample folder does not index a target
      outside it.
- [ ] `/static/js/app.js` returns 200 and the page's module entry loads; the
      old `/static/app.js` path is not required.
- [ ] `scripts.generate_demo_corpus` still imports (wrapper) and
      `tests/test_demo_corpus.py` passes.
- [ ] The frozen self-test finds `web/index.html` in both py2app and
      PyInstaller builds.
- [ ] Visual evidence exists for each OS (`evidence/<os>-*.png`).

### 8.3 Performance budgets

| Metric | Target | Current evidence |
| --- | --- | --- |
| Cold start to window | < 2.5 s (mac), < 3 s (win), < 4 s (Linux Qt) | to measure |
| First search after index | < 150 ms | 82 ms P50 at 500 notes, 137 ms at 2,000 |
| Index 2,000 notes | < 20 s | 12.5 s in this workspace |
| Memory idle | < 250 MB native, < 500 MB Qt Linux | to measure |
| Installer size | mac < 100 MB; win lite < 100 MB; win offline < 350 MB; Linux < 300 MB | estimate |

If the Linux Qt build exceeds 300 MB, the fallback is a `.deb` using GTK and a
documented `gir1.2-webkit2-4.1` dependency; do not silently switch without
testing.

---

## 9. Phased plan and effort

| Phase | Work | Output | Estimate |
| --- | --- | --- | --- |
| 0 | Approve route, app identity, icon, license, targets | decisions + assets | 1–2 h |
| 1 | Move web assets into package; split `app.js` into ES modules; `desktop.py`, `desktop_server.py`, `desktop_api.py`, `settings.py`, `resources.py`, `single_instance.py`, `logging_setup.py`; token/port; runs from source | window with real engine | 6–8 h |
| 2 | py2app setup + PyInstaller spec, package data, icons; build on macOS and one other OS; fix resources and hidden imports (uvicorn loops/protocols, watchdog observers) | first frozen builds | 5–7 h |
| 3 | Build on all three OS; no-install ZIP/AppImage; frozen self-test | downloadable artifacts | 4–6 h |
| 4 | DMG, Inno Setup with WebView2, `.deb`, desktop entry, CI matrix | installers | 4–6 h |
| 5 | Demo Lab, onboarding, About/menus, diagnostics, per-OS docs | submission-ready UX | 4–6 h |
| 6 | Clean-VM testing, signing decision, screenshots, demo video | release candidate | 3–5 h |
| 7 | P1 product features (Ranking Lab, filters, pagination, history, dark mode) | stronger demo | 1–3 days |

**Arithmetic:**

- Phases 0–6 sum to **27–40 hours** (1+6+5+4+4+4+3 = 27; 2+8+7+6+6+6+5 = 40).
  That is the polished path, including installers and clean-VM testing.
- The recommended minimum — phases 1–3 plus docs and a clean-VM pass (part of
  phases 5–6) — is **19–28 hours**: no-install builds on all three OS, but no
  installers or Demo Lab. The absolute no-install/portable path without docs
  or clean-VM testing is 15–21 hours, but it is not submission-ready.
- Signing adds roughly **3–6 hours** plus certificate wait time, and is not
  included above.
- If the deadline is under 20 hours: ship portable artifacts on all three OS,
  the install docs, and the frozen self-test; state that installers/signing are
  out of scope. Do not quietly drop an OS.

What to cut first if time slips: installers (ship ZIPs), dark mode, PDF/DOCX,
auto-update, multi-folder. Never cut: data directory correctness, token/host
protection, the frozen self-test, or the unsigned-launch instructions.

### 9.1 What is left to the builder

After approval, the builder owns: the module split in §5.2, the frontend move
and resource resolver, the desktop token/lifecycle work, the py2app and
PyInstaller packaging, the CI matrix, the Demo Lab generator, and the clean-VM
checks. The search engine, ranking, snippets and ingestion rules stay as they
are, apart from the symlink policy and query-redaction fixes. No further
product decisions are required beyond the five in §12; the recommended
defaults are marked there.

---

## 10. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation / fallback |
| --- | --- | --- | --- |
| py2app resource/signing surprise on macOS | Medium | High | Follow official setup.py; build in fresh venv; test on real macOS 13/14/15 |
| Linux Qt bundle too large or fails on clean VM | Medium | High | Test early; fallback to GTK `.deb` with documented WebKit dependency |
| Blank Linux window (GPU/WebKit) | Medium | High | Qt backend; software-rendering flag; test X11 + Wayland + NVIDIA/Intel |
| Windows 10 missing WebView2 | Medium | High | Bundle Fixed Version in the submitted installer; lite ZIP detects and explains |
| macOS Gatekeeper blocks unsigned app | High | High | Clear right-click/xattr instructions; optional Developer ID/notarize |
| Windows SmartScreen/AV flags build | High | Medium | Onedir, icon/version, sign if possible, document "Run anyway" |
| Frozen or non-editable install cannot find web assets | High | High | Move frontend into package data; resources resolver + self-test |
| DB writes into read-only app dir | Medium | High | `platformdirs` user data path; never use CWD; test read-only bundle |
| Current tests fail on Windows | High | Medium | Fix `os.geteuid`/chmod/symlink assumptions before CI |
| Demo corpus edge cases differ on Windows | High | Medium | Generate per-OS cases; UI reads live stats; don't hardcode 5 |
| Symlink indexes a file outside the folder | Medium | High | Skip file symlinks or enforce resolved target under root; test |
| Query text leaks into logs | Medium | Medium | Disable access logs; redact query on errors |
| Port already in use | Low | Medium | Ephemeral port; retry; no fixed 8000 |
| Data loss on reinstall | Low | High | Separate app data from bundle; backup before migration; never write notes |
| PySide6 LGPL compliance | Low | Low | Dynamic linking, include license/notices, do not statically link |
| Time overrun | High | High | Portable-build minimum; cut installers/signing/features first |

---

## 11. Submission bundle

Beyond the app, the evaluator should receive one folder:

```
MiniSearch-1.0.0/
  installers/            # .dmg, .exe, .AppImage/.deb (or no-install ZIPs)
  SHA256SUMS.txt
  README.md              # what it is, quickstart, screenshots
  INSTALL-macOS.md
  INSTALL-Windows.md
  INSTALL-Linux.md
  LICENSE
  THIRD_PARTY_NOTICES.md
  demo/                  # sample corpus or generator
  slides.pdf
  demo-video.mp4         # 90-second backup recording
  test-report.txt        # pytest summary + benchmark table
  viva-notes.md          # 12 likely questions + 20-second answers
```

The source remains in the repository; the bundle is what a non-technical
evaluator opens. Add a `--version` output and an About dialog that match the
bundle version.

**Visual evidence is done when** each OS has screenshots of: first-run, results
with the ranking panel, folder health/skips, and the installed app launching;
plus the 3-minute video. Store them as `evidence/<os>-<screen>.png` and put one
in the README. A screenshot from another OS is not evidence for this one.

---

## 12. Open decisions for you

**Only #1 blocks the plan.** #2–#5 are defaults the builder will use unless you
say otherwise.

1. **Route (blocking):** approve the pywebview shell with py2app on macOS and
   PyInstaller on Windows/Linux (recommended), or choose the Tauri 2 + Python
   sidecar stretch for native menus/tray/updater?
2. **Signing (default: unsigned):** ship unsigned with clear instructions, or
   is there budget/time for Apple and Windows certificates?
3. **Linux (default: Ubuntu 22.04/24.04, `.deb` primary + AppImage):** is that
   the evaluation target?
4. **Scope (default: P0; add Ranking Lab/pagination if time):** P0 only, or
   P0 + the P1 items?
5. **Identity (default: "MiniSearch", `io.github.<user>.minisearch`, simple
   magnifier icon):** final name, bundle identifier, icon direction, author
   name for the About box?

If the answer to (1) is "you choose", the recommendation is pywebview + py2app
+ PyInstaller, no-install builds first, unsigned, Ubuntu `.deb` + AppImage, P0
+ Ranking Lab if time allows.

---

## Appendix A — three-screen wireframe

Layout intent, not final visual styling; the existing palette and typography
carry over. These are the three screens the demo depends on.

```text
┌──────────────────────────────────┐
│ MiniSearch                 About │
│                                  │
│ Local notes, ranked and explained│
│                                  │
│  [ Choose a folder… ]            │
│  [ Try the sample notes ]        │
│                                  │
│ Recent: ~/notes  ~/research      │
│ Offline · no account · local     │
└──────────────────────────────────┘
```

```text
┌──────────────────────────────────────────────────────────────┐
│ MiniSearch   ~/notes   Watch [ ]   Health 31 · N   About     │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ search notes…                                   [ / ]    │ │
│ └──────────────────────────────────────────────────────────┘ │
│ ext:  path:  after:   Sort: relevance ▾   31 hits            │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ 1  Note title                         score 8.42  ▰▰▰▰▱ │ │
│ │    snippet with highlighted terms…                       │ │
│ │    tf 4 · df 12 · IDF 2.1 · BM25 7.9 · phrase +0.5      │ │
│ └──────────────────────────────────────────────────────────┘ │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ 2  Another note                       score 6.10  ▰▰▰▱▱ │ │
│ └──────────────────────────────────────────────────────────┘ │
│ [ Load more ]                                  Open / reveal │
└──────────────────────────────────────────────────────────────┘
```

```text
┌──────────────────────────────────────────────────────────────┐
│ Ranking Lab                                      Close       │
│ Query: search ranking                                        │
│ k1  [=======●=====]  1.2      b  [====●========]  0.75      │
│ Compare: #1  vs  #2                                          │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ term       tf   df   IDF    BM25    phrase   title       │ │
│ │ search      3   12   2.10   6.42    +0.50    +0.20       │ │
│ │ ranking     2    8   2.48   5.11    —        +0.30       │ │
│ └──────────────────────────────────────────────────────────┘ │
│ [ Copy ranking report ]        Formula: k1, b, tf, df, IDF   │
└──────────────────────────────────────────────────────────────┘
```

If a clickable mockup would help, I can turn these into an interactive
prototype next; the layout contract above is enough for the builder.

---

## 13. Evidence

- pywebview freezing guide (py2app on macOS; PyInstaller on Windows/Linux;
  unwanted backends must be excluded): <https://pywebview.flowrl.com/guide/freezing.html>
- pywebview py2app setup example (`WebKit`, `Foundation`, `webview`):
  <https://pywebview.flowrl.com/examples/py2app_setup>
- py2app release notes: "py2app won't work with editable installs":
  <https://py2app.readthedocs.io/en/latest/changelog.html>
- py2app installation/usage: <https://py2app.readthedocs.io/en/latest/install.html>
- Briefcase macOS packaging: <https://briefcase.beeware.org/en/latest/reference/platforms/macOS>
- Briefcase Windows packaging: <https://briefcase.beeware.org/en/stable/reference/platforms/windows/>
- Briefcase Linux AppImage limitation for WebKit2:
  <https://briefcase.beeware.org/en/stable/reference/platforms/linux/appimage>
- Toga WebView (Linux GTK/Qt table; WebKit2 system requirements):
  <https://toga.beeware.org/en/stable/reference/api/widgets/webview/>
- Toga Linux Qt backend: <https://toga.beeware.org/en/latest/reference/platforms/linux/qt>
- pywebview Linux installation (Qt vs GTK, WebKit2 packages):
  <https://pywebview.flowrl.com/guide/installation.html>
- pywebview WebKitGTK 2.52 + NVIDIA blank-window issue:
  <https://github.com/r0x0r/pywebview/issues/1875>
- GitHub Actions macOS 14 retirement (2026-11-02):
  <https://github.blog/changelog/2026-10-02-github-actions-macos-14-runner-image-retirement/>
- GitHub Actions macOS 13 retirement (2025-12-04):
  <https://github.blog/changelog/2025-09-19-github-actions-macos-13-runner-image-is-closing-down>
- GitHub-hosted runner labels (`macos-15`, `macos-15-intel`, `windows-2022`,
  `ubuntu-22.04`): <https://docs.github.com/en/actions/reference/runners/github-hosted-runners>
- WebView2 Evergreen vs Fixed Version, and distribution (offline installer
  ~127 MB; Fixed Version >250 MB): <https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/evergreen-vs-fixed-version>
- WebView2 distribution guidance:
  <https://learn.microsoft.com/microsoft-edge/webview2/concepts/distribution>
- Tauri 2 prerequisites (Rust, WebKitGTK, WebView2):
  <https://v2.tauri.app/start/prerequisites/>
- Tauri sidecar guidance: <https://v2.tauri.app/develop/sidecar>
- Example Tauri 2 + PyInstaller FastAPI sidecar:
  <https://github.com/dieharders/example-tauri-v2-python-server-sidecar>
- Apple notarization:
  <https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution>
