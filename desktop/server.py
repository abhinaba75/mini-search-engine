"""Lifecycle-managed uvicorn server for the desktop window.

The webview owns the main thread. The server runs in a daemon thread on a
socket that is bound before the thread starts, so the window can load the
known port immediately and the OS never exposes a fixed-port collision.
"""

from __future__ import annotations

import http.client
import json
import socket
import threading
import time
from dataclasses import dataclass
from typing import Any


@dataclass
class ServerHandle:
    server: Any
    thread: threading.Thread
    socket: socket.socket
    port: int
    base_url: str

    def stop(self, timeout: float = 8.0) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=timeout)
        try:
            self.socket.close()
        except OSError:  # pragma: no cover - already closed by uvicorn
            pass

    @property
    def alive(self) -> bool:
        return self.thread.is_alive()


def wait_for_health(port: int, *, timeout: float = 12.0) -> None:
    """Wait until /api/health answers, without honoring HTTP_PROXY.

    ``urllib`` reads proxy environment variables, which can make a healthy
    loopback server look dead on a developer or CI machine. ``http.client``
    talks directly to 127.0.0.1.
    """
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=0.8)
        try:
            connection.request("GET", "/api/health")
            response = connection.getresponse()
            payload = json.loads(response.read().decode("utf-8"))
            if response.status == 200 and payload.get("status") == "ok":
                return
        except (OSError, ValueError, http.client.HTTPException) as exc:
            last_error = exc
        finally:
            connection.close()
        time.sleep(0.08)
    raise RuntimeError(f"MiniSearch server did not become ready on port {port}: {last_error}")


def start_server(app: Any, *, host: str = "127.0.0.1") -> ServerHandle:
    import uvicorn

    if host != "127.0.0.1":
        raise ValueError("The desktop server may only bind to loopback (127.0.0.1).")

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, 0))
    sock.listen(128)
    port = int(sock.getsockname()[1])

    config = uvicorn.Config(
        app,
        host=host,
        port=port,
        log_config=None,
        access_log=False,
        lifespan="on",
        server_header=False,
        date_header=False,
    )
    server = uvicorn.Server(config)
    failure: list[BaseException] = []

    def run() -> None:
        try:
            server.run(sockets=[sock])
        except BaseException as exc:  # pragma: no cover - defensive thread boundary
            failure.append(exc)

    thread = threading.Thread(target=run, name="minisearch-server", daemon=True)
    thread.start()

    try:
        wait_for_health(port)
    except Exception:
        server.should_exit = True
        thread.join(timeout=5)
        try:
            sock.close()
        except OSError:
            pass
        if failure:
            raise RuntimeError(f"Search server failed to start: {failure[0]}") from failure[0]
        raise

    return ServerHandle(
        server=server,
        thread=thread,
        socket=sock,
        port=port,
        base_url=f"http://{host}:{port}",
    )
