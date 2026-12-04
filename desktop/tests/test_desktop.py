from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from desktop.bridge import DesktopBridge
from desktop.logging_setup import PrivacyFilter
from desktop.security import DesktopSecurityMiddleware
from desktop.settings import DesktopSettings, SettingsStore
from search_engine.api import create_app
from search_engine.contracts import DocumentContent, IndexStats
from search_engine.mock_engine import MockSearchEngine

TOKEN = "test-session-token"


def make_client() -> TestClient:
    api = create_app(MockSearchEngine())
    secured = DesktopSecurityMiddleware(
        api,
        token=TOKEN,
        allowed_hosts=("testserver",),
    )
    return TestClient(secured, base_url="http://testserver")


def authenticate(client: TestClient) -> None:
    response = client.get(f"/?token={TOKEN}", follow_redirects=False)
    assert response.status_code == 302
    assert "minisearch_session" in response.headers["set-cookie"]


def test_api_requires_desktop_session() -> None:
    client = make_client()
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/stats").status_code == 401
    assert client.get("/api/search?q=bm25").status_code == 401
    assert client.delete("/api/index").status_code == 401


def test_token_sets_httponly_cookie_and_unlocks_api() -> None:
    client = make_client()
    authenticate(client)
    stats = client.get("/api/stats")
    assert stats.status_code == 200
    assert stats.headers["cache-control"] == "no-store"
    assert stats.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in stats.headers["content-security-policy"]


def test_csp_allows_pywebview_eval_bridge_without_inline_scripts() -> None:
    client = make_client()
    authenticate(client)
    for route in ("/", "/static/desktop.js", "/api/stats"):
        response = client.get(route)
        assert response.status_code == 200
        csp = response.headers["content-security-policy"]
        directives = {
            part.strip().split(" ", 1)[0]: part.strip()
            for part in csp.split(";")
            if part.strip()
        }
        assert directives["script-src"] == "script-src 'self' 'unsafe-eval'"
        assert "'unsafe-inline'" not in directives["script-src"]
        assert directives["frame-ancestors"] == "frame-ancestors 'none'"


def test_bad_token_is_rejected() -> None:
    client = make_client()
    response = client.get("/?token=wrong", follow_redirects=False)
    assert response.status_code == 401


def test_foreign_host_is_rejected() -> None:
    client = make_client()
    response = client.get("/api/health", headers={"Host": "attacker.example"})
    assert response.status_code == 421


def test_interactive_docs_are_not_shipped() -> None:
    client = make_client()
    authenticate(client)
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_routes_are_served_after_auth() -> None:
    client = make_client()
    authenticate(client)
    sample = Path(__file__).resolve().parents[1] / "assets" / "sample_notes"
    indexed = client.post(
        "/api/index",
        json={"folder_path": str(sample), "incremental": True},
    )
    assert indexed.status_code == 200
    response = client.get("/api/search?q=bm25")
    assert response.status_code == 200
    assert response.json()["total_hits"] > 0


def test_settings_are_atomic_and_ignore_unknown_keys(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    store.save(DesktopSettings(last_folder="~/notes", window_width=1440))
    payload = json.loads((tmp_path / "settings.json").read_text())
    payload["future_option"] = True
    (tmp_path / "settings.json").write_text(json.dumps(payload))
    loaded = store.load()
    assert loaded.last_folder == "~/notes"
    assert loaded.window_width == 1440
    assert not (tmp_path / "settings.json.tmp").exists()


class _BridgeEngine:
    def __init__(self, root: Path, note: Path):
        self.root = root
        self.note = note

    def get_document(self, doc_id: int) -> DocumentContent | None:
        if doc_id != 7:
            return None
        return DocumentContent(
            doc_id=7,
            path=str(self.note),
            relative_path=self.note.name,
            filename=self.note.name,
            encoding="utf-8",
            size_bytes=self.note.stat().st_size,
            word_count=3,
            content=self.note.read_text(encoding="utf-8"),
        )

    def get_stats(self) -> IndexStats | None:
        return IndexStats(folder_path=str(self.root), total_scanned=1)


def test_bridge_only_opens_paths_inside_the_index(tmp_path: Path) -> None:
    root = tmp_path / "notes"
    root.mkdir()
    inside = root / "note.md"
    inside.write_text("hello", encoding="utf-8")
    outside = tmp_path / "outside.md"
    outside.write_text("secret", encoding="utf-8")

    opened: list[Path] = []
    store = SettingsStore(tmp_path / "settings.json")
    bridge = DesktopBridge(
        engine=_BridgeEngine(root, inside),
        settings_store=store,
        sample_source=None,
        data_dir=tmp_path / "data",
        log_path=tmp_path / "minisearch.log",
        open_func=opened.append,
        reveal_func=opened.append,
    )
    assert bridge.open_document(7) == {"ok": True}
    assert opened == [inside]

    escaped = DesktopBridge(
        engine=_BridgeEngine(root, outside),
        settings_store=store,
        sample_source=None,
        data_dir=tmp_path / "data",
        log_path=tmp_path / "minisearch.log",
        open_func=opened.append,
        reveal_func=opened.append,
    )
    result = escaped.open_document(7)
    assert result["ok"] is False
    assert opened == [inside]


def test_bridge_creates_a_sample_folder(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    bridge = DesktopBridge(
        engine=MockSearchEngine(),
        settings_store=store,
        sample_source=Path(__file__).resolve().parents[1] / "assets" / "sample_notes",
        data_dir=tmp_path,
        log_path=tmp_path / "minisearch.log",
    )
    sample = bridge.sample_folder()
    assert sample is not None
    assert Path(sample).is_dir()
    assert any(Path(sample).iterdir())
    assert bridge.get_bootstrap()["sample_folder"] == sample


def test_bridge_shows_a_precreated_about_window(tmp_path: Path) -> None:
    shown: list[str] = []

    class _AboutWindow:
        def show(self) -> None:
            shown.append("shown")

    bridge = DesktopBridge(
        engine=MockSearchEngine(),
        settings_store=SettingsStore(tmp_path / "settings.json"),
        sample_source=None,
        data_dir=tmp_path,
        log_path=tmp_path / "minisearch.log",
    )
    assert bridge.show_about()["ok"] is False
    bridge.about_window = _AboutWindow()
    assert bridge.show_about()["ok"] is True
    assert shown == ["shown"]


def test_desktop_log_filter_redacts_queries_and_paths() -> None:
    record = logging.LogRecord(
        "search_engine.api",
        logging.ERROR,
        __file__,
        1,
        "Search failed for query %r",
        ("private diary entry",),
        None,
    )
    assert PrivacyFilter().filter(record) is True
    assert "private diary" not in record.getMessage()
    assert "redacted" in record.getMessage()

    path_record = logging.LogRecord(
        "search_engine.watcher",
        logging.ERROR,
        __file__,
        2,
        "Live re-index failed for %s",
        ("/Users/me/private-notes",),
        None,
    )
    PrivacyFilter().filter(path_record)
    assert "private-notes" not in path_record.getMessage()

    indexing_record = logging.LogRecord(
        "search_engine.api",
        logging.ERROR,
        __file__,
        3,
        "Indexing failed for %s",
        ("/Users/me/private-notes",),
        None,
    )
    PrivacyFilter().filter(indexing_record)
    assert "private-notes" not in indexing_record.getMessage()

    try:
        raise OSError("/Users/me/private-notes/settings.json")
    except OSError:
        startup_record = logging.LogRecord(
            "minisearch.desktop",
            logging.ERROR,
            __file__,
            3,
            "Desktop startup failed",
            (),
            sys.exc_info(),
        )
    PrivacyFilter().filter(startup_record)
    assert startup_record.exc_info is None
    assert "private-notes" not in startup_record.getMessage()

    safe = logging.LogRecord(
        "search_engine.api", logging.INFO, __file__, 4, "Server started", (), None
    )
    PrivacyFilter().filter(safe)
    assert safe.getMessage() == "Server started"
