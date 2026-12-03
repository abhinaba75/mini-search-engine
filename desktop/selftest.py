"""Frozen-runtime self-test for MiniSearch Desktop.

This module deliberately never imports pywebview. It verifies the packaged
frontend, the session boundary, the sample corpus and the search path on a
headless CI runner.
"""

from __future__ import annotations

import http.client
import json
import secrets
import tempfile
from typing import Any

from .paths import ensure_app_dirs, resolve_paths
from .resources import demo_notes_dir
from .runtime import build_runtime
from .server import ServerHandle, start_server


def _request(
    port: int,
    method: str,
    path: str,
    *,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    request_headers = dict(headers or {})
    if body is not None:
        request_headers.setdefault("Content-Type", "application/json")
        request_headers.setdefault("Content-Length", str(len(body)))
    connection.request(method, path, body=body, headers=request_headers)
    response = connection.getresponse()
    payload = response.read()
    response_headers = {key.lower(): value for key, value in response.getheaders()}
    connection.close()
    return response.status, response_headers, payload


def run_self_test(*, verbose: bool = True) -> int:
    """Probe the secured desktop server without opening a window."""
    checks: list[tuple[str, bool, str]] = []
    with tempfile.TemporaryDirectory(prefix="minisearch-selftest-") as temp:
        paths = resolve_paths(temp)
        ensure_app_dirs(paths)
        token = secrets.token_urlsafe(24)
        engine: Any = None
        handle: ServerHandle | None = None
        try:
            engine, app = build_runtime(paths, token)
            handle = start_server(app)

            status, _headers, _body = _request(handle.port, "GET", "/api/health")
            checks.append(("health is reachable", status == 200, f"HTTP {status}"))

            status, _headers, _body = _request(handle.port, "GET", "/api/stats")
            checks.append(("api requires a session", status == 401, f"HTTP {status}"))

            status, headers, _body = _request(handle.port, "GET", f"/?token={token}")
            set_cookie = headers.get("set-cookie", "")
            cookie = set_cookie.split(";", 1)[0] if set_cookie else ""
            checks.append(("token bootstraps a cookie", status == 302 and bool(cookie), f"HTTP {status}"))

            cookie_headers = {"Cookie": cookie}
            status, _headers, body = _request(handle.port, "GET", "/", headers=cookie_headers)
            checks.append(("frontend is served", status == 200 and b"MiniSearch" in body, f"HTTP {status}"))

            status, _headers, _body = _request(
                handle.port, "GET", "/static/styles.css", headers=cookie_headers
            )
            checks.append(("static assets are served", status == 200, f"HTTP {status}"))

            status, _headers, _body = _request(handle.port, "GET", "/docs", headers=cookie_headers)
            checks.append(("interactive docs are blocked", status == 404, f"HTTP {status}"))

            status, _headers, _body = _request(
                handle.port,
                "GET",
                "/api/stats",
                headers={**cookie_headers, "Host": "attacker.example"},
            )
            checks.append(("foreign host is rejected", status == 421, f"HTTP {status}"))

            status, _headers, _body = _request(
                handle.port, "GET", "/api/stats", headers=cookie_headers
            )
            checks.append(("authenticated API works", status == 200, f"HTTP {status}"))

            sample = demo_notes_dir()
            if sample is not None:
                request_body = json.dumps(
                    {"folder_path": str(sample), "incremental": False}
                ).encode("utf-8")
                status, _headers, _body = _request(
                    handle.port,
                    "POST",
                    "/api/index",
                    body=request_body,
                    headers=cookie_headers,
                )
                checks.append(("sample corpus indexes", status == 200, f"HTTP {status}"))

                status, _headers, body = _request(
                    handle.port,
                    "GET",
                    "/api/search?q=ranking&limit=5",
                    headers=cookie_headers,
                )
                found = status == 200 and json.loads(body).get("total_hits", 0) > 0
                checks.append(("ranking search returns hits", found, f"HTTP {status}"))
            else:
                # Packaging always includes sample_notes. A source tree may
                # intentionally omit it; that is not a server failure.
                print("[SKIP] bundled sample corpus not found; testing the empty-library path.")

            status, _headers, _body = _request(handle.port, "GET", "/api/health")
            checks.append(("server is still live", status == 200, f"HTTP {status}"))
        except Exception as exc:
            checks.append(("self-test completed without an exception", False, str(exc)))
        finally:
            if engine is not None:
                try:
                    engine.stop_watching()
                except Exception:  # pragma: no cover - best-effort cleanup
                    pass
            if handle is not None:
                handle.stop()

    passed = all(ok for _name, ok, _detail in checks)
    if verbose:
        for name, ok, detail in checks:
            print(f"[{'PASS' if ok else 'FAIL'}] {name} — {detail}")
        print(f"MiniSearch self-test: {'PASS' if passed else 'FAIL'} ({len(checks)} checks)")
    return 0 if passed else 1
