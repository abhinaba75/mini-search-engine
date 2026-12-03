# Third-party notices

MiniSearch's own code is licensed under the MIT License in [LICENSE](LICENSE).

The runtime and the desktop build use the following open-source components.
Versions are resolved by `pyproject.toml` and `desktop/requirements.txt`; a
binary distributor should generate an exact inventory from the build
environment (for example with `pip-licenses`) and include the corresponding
license texts in the artifact.

## Runtime

| Component | License | Project |
| --- | --- | --- |
| FastAPI | MIT | https://github.com/fastapi/fastapi |
| Starlette | BSD-3-Clause | https://github.com/encode/starlette |
| Pydantic | MIT | https://github.com/pydantic/pydantic |
| Uvicorn | BSD-3-Clause | https://github.com/encode/uvicorn |
| charset-normalizer | MIT | https://github.com/jawah/charset_normalizer |
| RapidFuzz | MIT | https://github.com/rapidfuzz/RapidFuzz |
| watchdog | Apache-2.0 | https://github.com/gorakhargosh/watchdog |
| pypdf | BSD-3-Clause | https://github.com/py-pdf/pypdf |
| platformdirs | MIT | https://github.com/platformdirs/platformdirs |
| pywebview | BSD-3-Clause | https://github.com/r0x0r/pywebview |
| PySide6 / Qt 6 | LGPL-3.0 (or GPL-3.0 / commercial) | https://www.qt.io/qt-for-python |
| Microsoft Edge WebView2 Runtime (Windows) | Microsoft terms | https://developer.microsoft.com/microsoft-edge/webview2/ |
| SQLite | Public domain | https://www.sqlite.org/copyright.html |

## Build and test tools (not linked into the app)

| Component | License |
| --- | --- |
| PyInstaller | GPL-2.0-or-later with a bootloader exception |
| py2app | MIT |
| pytest | MIT |
| HTTPX | BSD-3-Clause |

## Qt / LGPL note for Linux builds

The Linux artifact links Qt dynamically through PySide6. Qt's LGPL-3.0 terms
allow replacement of the Qt libraries; the application does not statically
link or modify Qt. A distributor must include the LGPL-3.0 text, the Qt
copyright notice, and a way to obtain the corresponding Qt source. The Qt
source for the bundled version is available from
https://download.qt.io/official_releases/QtForPython/ and the PySide6 source
repository at https://code.qt.io/cgit/pyside/pyside-setup.git/.

The exact Qt/PySide6 version in a build can be printed with:

```bash
python -c "import PySide6; print(PySide6.__version__)"
```

## License texts

The full texts used by the distributed desktop build are included in
[`LICENSES/`](LICENSES/):

- [`MIT.txt`](LICENSES/MIT.txt) — MiniSearch, FastAPI, Pydantic, RapidFuzz, platformdirs, py2app, pytest
- [`BSD-3-Clause.txt`](LICENSES/BSD-3-Clause.txt) — Starlette, Uvicorn, HTTPX, pypdf, pywebview
- [`Apache-2.0.txt`](LICENSES/Apache-2.0.txt) — watchdog
- [`LGPL-3.0.txt`](LICENSES/LGPL-3.0.txt) — PySide6 / Qt 6
- [`GPL-2.0.txt`](LICENSES/GPL-2.0.txt) and [`GPL-3.0.txt`](LICENSES/GPL-3.0.txt) — PyInstaller and the alternative Qt licensing terms

A distributor must still ship the exact texts and copyright notices for the
resolved versions, plus Microsoft's WebView2 terms on Windows. `LICENSES/`
is the source-tree copy; `desktop/build.py` does not currently copy it into
portable archives, so include it when preparing a signed release.
