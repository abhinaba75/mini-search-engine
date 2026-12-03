# MiniSearch Desktop

A native window around the existing MiniSearch engine and the current
zero-build interface. Double-clicking an app bundle should feel like a note
tool, not a terminal command followed by a browser tab.

This is the **hybrid** of the two designs:

- **From the cross-platform desktop proposal:** native launch, folder picker,
  per-user data, loopback-only server, per-launch session cookie, host
  allowlist, CSP, single-instance guard, a self-test, and a packaging path for
  macOS, Windows and Linux.
- **From the shipped web UI:** the warm-paper visual system, dense result
  ledger, explainable BM25 breakdown, folder-health drawer, pagination,
  keyboard flow and responsive layout. The desktop shell does not replace the
  interface with the proposal's older wireframe.

## Run from source

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pip install -r desktop/requirements.txt

python -m desktop.app
```

On Linux, install a WebView backend first. `PySide6` is in the desktop
requirements and gives pywebview a bundled Qt WebEngine backend; GTK is used
only when Qt is unavailable and relies on the host's WebKitGTK.

A browser/CLI install is unchanged:

```bash
mini-search serve demo_notes
```

## Verify without a display

The frozen-runtime self-test starts the same secured server, checks the
frontend and auth boundary, indexes the sample corpus and runs a search before
stopping. It never imports pywebview.

```bash
python -m desktop.app --self-test
python -m pytest desktop/tests -q
```

A passing self-test is not a GUI test. Window rendering and native dialogs must
still be checked on a real desktop session for each OS. The CI workflow also
runs `--self-test` against each built artifact, which verifies the packaged
frontend, starter corpus, session boundary and search path.

## Build

Build on the target OS; PyInstaller and py2app are not cross-compilers.

```bash
# Linux or Windows: onedir build + portable ZIP + SHA256SUMS.txt
python desktop/build.py

# macOS: py2app .app + ZIP, and a DMG when hdiutil is available
python desktop/build.py --target macos
```

Outputs land in `dist/`:

| OS | Output | Backend |
| --- | --- | --- |
| Linux x86_64 | `MiniSearch-linux-*.zip` containing `MiniSearch/` | PyInstaller + Qt WebEngine |
| Windows x64 | `MiniSearch-windows-*.zip` containing `MiniSearch/` | PyInstaller + WebView2 |
| macOS arm64 / x86_64 | `MiniSearch-macos-*.zip` and `.dmg` | py2app + WKWebView |

The GitHub workflow in `.github/workflows/desktop-build.yml` builds all four
artifacts on their native runners, runs both test layers and executes the
frozen self-test. It is a build recipe, not a claim that artifacts were
produced in this checkout.

Windows builds are the **lite** form: they require the WebView2 runtime. It is
preinstalled on current Windows 11 and updated Windows 10. A fully offline
Windows 10 installer would need Microsoft's Fixed Version WebView2 runtime
bundled; that large optional payload is not included here.

Linux builds include Qt WebEngine. The `.deb` and AppImage wrappers are not
produced by `build.py`; the portable ZIP is the tested artifact. The desktop
entry in `desktop/packaging/linux/` is available for a package maintainer.

macOS builds are unsigned. Gatekeeper will require the documented right-click
Open path, or notarization with a Developer ID. The app bundle carries a
minimum macOS 13 target.

## What the desktop layer adds

- Native folder picker (`Browse…`) and `Cmd/Ctrl+O`.
- A one-click bundled sample corpus on first run.
- **Show in folder** and **Open in default app** in the note reader. Both
  accept a document id, resolve the path server-side and reject anything
  outside the indexed folder.
- Native File/Help menus, About sheet, log-folder access and About data.
- Rotating log at the platform log directory. Queries and note contents are
  never logged; uvicorn access logs are disabled.

## Security model

- Bind only `127.0.0.1`, never `0.0.0.0`, on an ephemeral port.
- Generate a random token per launch. The window opens `/?token=…`; the
  middleware sets an `HttpOnly; SameSite=Strict` cookie and redirects to `/`.
- Require the cookie (or `X-MiniSearch-Token` for tools) on every `/api/*`
  route except `/api/health`.
- Allow only `127.0.0.1` and `localhost` hosts; reject everything else with
  `421`.
- Block `/docs`, `/redoc` and `/openapi.json`; the browser/CLI server still
  exposes them for development.
- Add CSP, frame denial, `nosniff` and no-referrer headers.
- No CORS, no telemetry, no remote assets.
- The native bridge never accepts an arbitrary path from JavaScript.

The core API's own behavior is intentionally untouched, so the browser mode
keeps its existing contract and tests.

## Data locations

| Data | macOS | Windows | Linux |
| --- | --- | --- | --- |
| Index | `~/Library/Application Support/MiniSearch/index.db` | `%LOCALAPPDATA%\MiniSearch\index.db` | `~/.local/share/MiniSearch/index.db` |
| Settings | `~/Library/Application Support/MiniSearch/settings.json`* | `%LOCALAPPDATA%\MiniSearch\settings.json`* | `~/.config/MiniSearch/settings.json` |
| Logs | `~/Library/Logs/MiniSearch/minisearch.log` | `%LOCALAPPDATA%\MiniSearch\logs` | `~/.local/state/MiniSearch/logs` |
| Sample notes | `…/MiniSearch/sample_notes` | `…\MiniSearch\sample_notes` | `…/MiniSearch/sample_notes` |

\* `platformdirs` chooses the exact platform config directory. Pass
`--data-dir PATH` or set `MINI_SEARCH_DATA_DIR` for a portable/test layout.

The engine remains the source of truth for the indexed folder. Settings only
remember the last folder, and the existing `/api/stats` decides what is truly
indexed on startup. Notes are never written to.

## Packaging notes

- `desktop/pyinstaller.spec` collects the frontend and the sanitized starter
  corpus as data, plus pywebview and uvicorn's dynamic imports. `--onedir` is
  deliberate: faster startup and fewer antivirus false positives than `--onefile`.
  The repo's larger `demo_notes` corpus is generated, git-ignored and reserved
  for source runs and tests; frozen builds use the portable starter notes.
- `desktop/setup_py2app.py` places `frontend/` and
  `desktop/assets/sample_notes/` in the app's Resources directory. Add
  `desktop/assets/MiniSearch.icns` before shipping a branded macOS icon;
  py2app will fail if the configured icon file is absent.
- `desktop/packaging/windows/MiniSearch.iss` is an Inno Setup recipe for a
  per-user install. Build the portable app first.
- No signing keys, Apple credentials or tokens belong in this repository.

## Deliberately out of scope

Signed installers, auto-updates, tray/global hotkey, a WebView2 fixed-version
payload, multi-folder libraries, PDF/Office ingestion and cloud sync. The
original proposal's Ranking Lab, filters and search history are also not part
of this pass; pagination and the explainable ranking panel already ship.

## Attribution and licenses

The app's own code is MIT; the repository's `LICENSE` is the authoritative
text. Both packaging paths copy `LICENSE`, `THIRD_PARTY_NOTICES.md` and
`LICENSES/` into the artifact. Runtime dependencies and their licenses are listed in
`THIRD_PARTY_NOTICES.md`. In short: **pywebview** (BSD-3-Clause),
**platformdirs** (MIT), **PyInstaller** (GPL-2.0-or-later with a bootloader
exception) and **PySide6/Qt** (LGPL-3.0) on Linux. Qt is dynamically linked
and can be replaced, so a Linux distributor must ship the LGPL notices and
Qt license texts alongside the app; the notice file names the source and
replacement path.
