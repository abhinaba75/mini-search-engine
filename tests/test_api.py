from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from search_engine.api import create_app
from search_engine.engine import MiniSearchEngine
from search_engine.mock_engine import MockSearchEngine


@pytest.fixture()
def client(tmp_path: Path):
    engine = MiniSearchEngine(tmp_path / "api.db")
    app = create_app(engine)
    with TestClient(app) as test_client:
        yield test_client, engine


def test_health_and_stats_before_index(client) -> None:
    test_client, _engine = client
    assert test_client.get("/api/health").json() == {"status": "ok", "indexed": False}
    assert test_client.get("/api/stats").json() == {"indexed": False}


def test_index_search_and_document_flow(client, notes_folder: Path) -> None:
    test_client, _engine = client
    response = test_client.post(
        "/api/index", json={"folder_path": str(notes_folder), "incremental": True}
    )
    assert response.status_code == 200
    stats = response.json()
    assert stats["indexed_count"] == 4
    assert stats["folder_path"] == str(notes_folder.resolve())

    health = test_client.get("/api/health").json()
    assert health["indexed"] is True

    search = test_client.get("/api/search", params={"q": "search engine"})
    assert search.status_code == 200
    body = search.json()
    assert body["total_hits"] >= 3
    assert body["hits"][0]["filename"] == "alpha.txt"
    assert body["hits"][0]["normalized_pct"] == 100.0
    assert body["hits"][0]["score_breakdown"]["terms"]

    doc_id = body["hits"][0]["doc_id"]
    document = test_client.get(f"/api/documents/{doc_id}")
    assert document.status_code == 200
    assert document.json()["filename"] == body["hits"][0]["filename"]
    assert test_client.get("/api/documents/999999").status_code == 404


def test_invalid_folder_requests_return_400(client, tmp_path: Path) -> None:
    test_client, _engine = client
    assert (
        test_client.post("/api/index", json={"folder_path": ""}).status_code == 400
    )
    assert (
        test_client.post("/api/index", json={"folder_path": "/does/not/exist"}).status_code
        == 400
    )
    file_path = tmp_path / "file.txt"
    file_path.write_text("search", encoding="utf-8")
    assert (
        test_client.post("/api/index", json={"folder_path": str(file_path)}).status_code
        == 400
    )


def test_blank_and_hostile_queries_are_200(client, notes_folder: Path) -> None:
    test_client, _engine = client
    test_client.post("/api/index", json={"folder_path": str(notes_folder)})

    blank = test_client.get("/api/search", params={"q": ""})
    assert blank.status_code == 200
    assert blank.json()["total_hits"] == 0
    assert blank.json()["warning"]

    for query in ["c++", "foo-bar", 'NEAR("x"', "AND OR NOT", "a*b:c", '"-"']:
        response = test_client.get("/api/search", params={"q": query})
        assert response.status_code == 200, query
        assert response.json()["total_hits"] >= 0


def test_search_pagination_and_clamping(client, notes_folder: Path) -> None:
    test_client, _engine = client
    test_client.post("/api/index", json={"folder_path": str(notes_folder)})
    response = test_client.get(
        "/api/search", params={"q": "search", "limit": 0, "offset": -5}
    )
    assert response.status_code == 200
    assert len(response.json()["hits"]) == 1

    huge = test_client.get("/api/search", params={"q": "search", "limit": 5000})
    assert huge.status_code == 200
    assert len(huge.json()["hits"]) <= 100


def test_watcher_requires_an_index(client) -> None:
    test_client, _engine = client
    assert (
        test_client.post("/api/watcher", json={"enabled": True}).status_code == 409
    )
    assert (
        test_client.post("/api/watcher", json={"enabled": False}).status_code == 200
    )


def test_watcher_toggles_after_index(client, notes_folder: Path) -> None:
    test_client, _engine = client
    test_client.post("/api/index", json={"folder_path": str(notes_folder)})
    enabled = test_client.post("/api/watcher", json={"enabled": True})
    assert enabled.status_code == 200
    assert enabled.json()["watcher_active"] is True
    assert test_client.get("/api/stats").json()["watcher_active"] is True

    disabled = test_client.post("/api/watcher", json={"enabled": False})
    assert disabled.status_code == 200
    assert disabled.json()["watcher_active"] is False


def test_frontend_and_static_assets_are_served(client) -> None:
    test_client, _engine = client
    page = test_client.get("/")
    assert page.status_code == 200
    assert "text/html" in page.headers["content-type"]
    assert "MiniSearch" in page.text
    assert 'id="delete-db-btn"' in page.text

    assert test_client.get("/static/styles.css").status_code == 200
    assert test_client.get("/static/app.js").status_code == 200


def test_delete_index_endpoint_removes_database_and_resets_stats(
    client, notes_folder: Path
) -> None:
    test_client, engine = client
    db_path = Path(engine.db_path)
    assert test_client.post("/api/index", json={"folder_path": str(notes_folder)}).status_code == 200
    assert db_path.is_file()
    assert test_client.get("/api/health").json()["indexed"] is True

    deleted = test_client.delete("/api/index")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
    assert deleted.json()["freed_bytes"] > 0
    assert not db_path.exists()

    assert test_client.get("/api/health").json() == {"status": "ok", "indexed": False}
    assert test_client.get("/api/stats").json() == {"indexed": False}
    assert not db_path.exists()

    reindexed = test_client.post("/api/index", json={"folder_path": str(notes_folder)})
    assert reindexed.status_code == 200
    assert db_path.is_file()


def test_mock_engine_satisfies_the_same_api(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "bm25-explained.md").write_text("BM25 ranking notes.\n", encoding="utf-8")
    app = create_app(MockSearchEngine())
    with TestClient(app) as mock_client:
        assert mock_client.get("/api/health").json()["indexed"] is False
        indexed = mock_client.post("/api/index", json={"folder_path": str(folder)})
        assert indexed.status_code == 200
        assert indexed.json()["indexed_count"] == 5
        response = mock_client.get("/api/search", params={"q": "bm25"})
        assert response.status_code == 200
        assert response.json()["total_hits"] >= 1
        assert mock_client.get("/api/documents/1").status_code == 200
        assert mock_client.delete("/api/index").status_code == 200
        assert mock_client.get("/api/health").json()["indexed"] is False


def test_delete_index_without_an_index_reports_zero_freed_bytes(client) -> None:
    test_client, _engine = client
    deleted = test_client.delete("/api/index")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True, "freed_bytes": 0}
    assert test_client.get("/api/health").json() == {"status": "ok", "indexed": False}


def test_delete_index_returns_501_when_engine_cannot_delete() -> None:
    service = MockSearchEngine()
    service.delete_database = None  # type: ignore[method-assign]
    app = create_app(service)
    with TestClient(app) as test_client:
        response = test_client.delete("/api/index")
    assert response.status_code == 501
    assert "does not support deleting" in response.json()["detail"]


def test_watcher_returns_409_when_it_cannot_start(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    service = MockSearchEngine()
    app = create_app(service)
    with TestClient(app) as test_client:
        test_client.post("/api/index", json={"folder_path": str(folder)})
        service.start_watching = lambda: False  # type: ignore[method-assign]
        unavailable = test_client.post("/api/watcher", json={"enabled": True})
        assert unavailable.status_code == 409
        assert "unavailable" in unavailable.json()["detail"]

        def fail_to_start() -> bool:
            raise RuntimeError("observer failed")

        service.start_watching = fail_to_start  # type: ignore[method-assign]
        failed = test_client.post("/api/watcher", json={"enabled": True})
        assert failed.status_code == 409
        assert "could not start" in failed.json()["detail"]


def test_search_failure_returns_a_safe_warning(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    service = MockSearchEngine()
    app = create_app(service)
    with TestClient(app) as test_client:
        test_client.post("/api/index", json={"folder_path": str(folder)})

        def fail_search(*args, **kwargs):
            raise RuntimeError("broken index")

        service.search = fail_search  # type: ignore[method-assign]
        response = test_client.get("/api/search", params={"q": "bm25"})
    assert response.status_code == 200
    body = response.json()
    assert body["total_hits"] == 0
    assert "Search failed safely" in body["warning"]
    assert "broken index" in body["warning"]
