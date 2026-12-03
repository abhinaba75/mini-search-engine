"""Security boundary for the desktop HTTP server.

The browser/CLI server is intentionally simple and unauthenticated on
loopback. The desktop build is not: a per-launch bearer token becomes an
HttpOnly same-site cookie after the initial window URL is opened. Every API
route except the readiness probe requires that cookie.

This is an ASGI wrapper rather than an edit to ``api.py`` so the frozen API
contract and its tests stay untouched.
"""

from __future__ import annotations

import json
import secrets
from http.cookies import SimpleCookie
from typing import Any, Awaitable, Callable, Iterable
from urllib.parse import parse_qs

from starlette.datastructures import Headers

ASGIApp = Callable[[dict[str, Any], Callable[..., Any], Callable[..., Any]], Awaitable[None]]
Send = Callable[[dict[str, Any]], Awaitable[None]]

COOKIE_NAME = "minisearch_session"
TOKEN_HEADER = "x-minisearch-token"

SECURITY_HEADERS = {
    b"x-frame-options": b"DENY",
    b"x-content-type-options": b"nosniff",
    b"referrer-policy": b"no-referrer",
    b"permissions-policy": b"camera=(), microphone=(), geolocation=()",
    # pywebview builds window.pywebview.api with `new Function(...)` and resolves
    # bridge calls / evaluate_js via `eval(...)`, so `script-src` must allow
    # `'unsafe-eval'` while keeping inline scripts and remote origins blocked.
    b"content-security-policy": (
        b"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        b"script-src 'self' 'unsafe-eval'; connect-src 'self'; font-src 'self'; "
        b"frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    ),
}


def _hostname(host_header: str) -> str:
    """Extract a lowercase hostname from a Host header without port."""
    host = host_header.strip()
    if host.startswith("["):
        end = host.find("]")
        return host[1:end].lower() if end > 0 else ""
    return host.rsplit(":", 1)[0].lower() if ":" in host else host.lower()


def _cookie_token(scope: dict[str, Any]) -> str:
    raw = Headers(scope=scope).get("cookie", "")
    if not raw:
        return ""
    try:
        cookies = SimpleCookie()
        cookies.load(raw)
        morsel = cookies.get(COOKIE_NAME)
        return morsel.value if morsel is not None else ""
    except (ValueError, TypeError):
        return ""


class DesktopSecurityMiddleware:
    """ASGI middleware for the local desktop server.

    ``allowed_hosts`` contains hostnames, not host:port pairs, so the
    middleware can be built before the ephemeral socket is bound. The server
    only ever binds to 127.0.0.1.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        token: str,
        allowed_hosts: Iterable[str] = ("127.0.0.1", "localhost"),
        cookie_name: str = COOKIE_NAME,
        block_docs: bool = True,
    ):
        if not token:
            raise ValueError("Desktop security requires a non-empty session token.")
        self.app = app
        self.token = token
        self.allowed_hosts = frozenset(host.lower() for host in allowed_hosts)
        self.cookie_name = cookie_name
        self.block_docs = block_docs

    async def __call__(self, scope: dict[str, Any], receive: Callable[..., Any], send: Send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        headers = Headers(scope=scope)
        host = _hostname(headers.get("host", ""))

        if self.allowed_hosts and host not in self.allowed_hosts:
            await self._plain(send, 421, "Misdirected Request", no_store=True)
            return

        if self.block_docs and path in {"/docs", "/redoc", "/openapi.json"}:
            await self._plain(send, 404, "Not Found", no_store=True)
            return

        query = parse_qs(scope.get("query_string", b"").decode("latin-1"))
        if path == "/" and query.get("token"):
            supplied = query["token"][0]
            if secrets.compare_digest(supplied, self.token):
                await self._send_token_redirect(send)
            else:
                await self._plain(send, 401, "Unauthorized", no_store=True)
            return

        if path.startswith("/api/") and path != "/api/health":
            supplied = _cookie_token(scope) or headers.get(TOKEN_HEADER, "")
            if not supplied or not secrets.compare_digest(supplied, self.token):
                await self._plain(send, 401, "Unauthorized", no_store=True)
                return

        await self.app(scope, receive, self._header_sender(send, no_store=path.startswith("/api/")))

    @staticmethod
    def _header_sender(send: Send, *, no_store: bool) -> Send:
        async def wrapped(message: dict[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                raw_headers: list[tuple[bytes, bytes]] = list(message.get("headers", []))
                existing = {key.lower() for key, _value in raw_headers}
                for key, value in SECURITY_HEADERS.items():
                    if key not in existing:
                        raw_headers.append((key, value))
                if no_store and b"cache-control" not in existing:
                    raw_headers.append((b"cache-control", b"no-store"))
                message = {**message, "headers": raw_headers}
            await send(message)

        return wrapped

    async def _send_token_redirect(self, send: Send) -> None:
        cookie = f"{self.cookie_name}={self.token}; Path=/; HttpOnly; SameSite=Strict"
        message = {
            "type": "http.response.start",
            "status": 302,
            "headers": [
                (b"location", b"/"),
                (b"set-cookie", cookie.encode("latin-1")),
                (b"content-length", b"0"),
                (b"cache-control", b"no-store"),
                (b"x-frame-options", b"DENY"),
                (b"content-security-policy", SECURITY_HEADERS[b"content-security-policy"]),
                (b"x-content-type-options", b"nosniff"),
            ],
        }
        await send(message)
        await send({"type": "http.response.body", "body": b""})

    @staticmethod
    async def _plain(send: Send, status: int, detail: str, *, no_store: bool = False) -> None:
        body = json.dumps({"detail": detail}).encode("utf-8")
        headers = [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            (b"x-frame-options", b"DENY"),
            (b"x-content-type-options", b"nosniff"),
            (b"content-security-policy", SECURITY_HEADERS[b"content-security-policy"]),
        ]
        if no_store:
            headers.append((b"cache-control", b"no-store"))
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
