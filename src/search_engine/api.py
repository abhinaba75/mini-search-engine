"""FastAPI surface for the Mini Search Engine.

The seven endpoints frozen in ``SPEC.md`` section 9, plus ``DELETE /api/index``
(reset the index) and the zero-build frontend mounted from ``frontend/``.  The engine is injected through
``app.state.engine`` and the :class:`SearchServiceProtocol`, so tests and the
UI branch can run against :class:`MockSearchEngine` before the real engine
exists.

The default :class:`MiniSearchEngine` is imported lazily inside the lifespan
hook: importing this module never requires the core engine modules.
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from collections.abc import AsyncIterator
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .contracts import (
    DocumentContent,
    HealthResponse,
    IndexRequest,
    IndexStats,
    SearchResponse,
    SearchServiceProtocol,
    WatcherRequest,
    WatcherState,
)

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = ".index/mini_search.db"
FRONTEND_DIR = Path(
    os.environ.get("MINI_SEARCH_FRONTEND")
    or (Path(__file__).resolve().parents[2] / "frontend")
)


def _build_default_engine() -> SearchServiceProtocol:
    """Import the real engine only when the app actually starts."""
    from .engine import MiniSearchEngine

    return MiniSearchEngine(os.environ.get("MINI_SEARCH_DB", DEFAULT_DB_PATH))


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    if getattr(app.state, "engine", None) is None:
        app.state.engine = _build_default_engine()
    yield
    engine = getattr(app.state, "engine", None)
    if engine is not None and hasattr(engine, "stop_watching"):
        try:
            engine.stop_watching()
        except Exception:  # pragma: no cover - best-effort shutdown
            logger.exception("Failed to stop the folder watcher on shutdown")


def create_app(engine: SearchServiceProtocol | None = None) -> FastAPI:
    """Build the REST application, optionally around an injected engine."""
    app = FastAPI(
        title="Mini Search Engine",
        version=__version__,
        description=(
            "Local full-text search over text notes: SQLite FTS5 candidate "
            "retrieval plus an explainable Lucene-BM25 reranker."
        ),
        lifespan=_lifespan,
    )
    app.state.engine = engine

    def get_engine(request: Request) -> SearchServiceProtocol:
        current = getattr(request.app.state, "engine", None)
        if current is None:
            current = _build_default_engine()
            request.app.state.engine = current
        return current

    # ------------------------------------------------------------------ health
    @app.get("/api/health", response_model=HealthResponse)
    def health(service: SearchServiceProtocol = Depends(get_engine)) -> HealthResponse:
        return HealthResponse(status="ok", indexed=service.get_stats() is not None)

    # ------------------------------------------------------------------- index
    @app.post("/api/index", response_model=IndexStats)
    def index_folder(
        payload: IndexRequest,
        service: SearchServiceProtocol = Depends(get_engine),
    ) -> IndexStats:
        if not payload.folder_path.strip():
            raise HTTPException(status_code=400, detail="Folder path is required.")
        folder = Path(payload.folder_path).expanduser()
        try:
            folder = folder.resolve()
        except OSError as exc:
            raise HTTPException(
                status_code=400, detail=f"Invalid folder path: {exc}"
            ) from exc
        if not folder.exists():
            raise HTTPException(
                status_code=400, detail=f"Folder does not exist: {folder}"
            )
        if not folder.is_dir():
            raise HTTPException(
                status_code=400, detail=f"Not a directory: {folder}"
            )
        try:
            return service.index_folder(str(folder), incremental=payload.incremental)
        except (FileNotFoundError, PermissionError, NotADirectoryError) as exc:
            raise HTTPException(
                status_code=400, detail=f"Folder cannot be read: {exc}"
            ) from exc
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Indexing failed for %s", folder)
            raise HTTPException(
                status_code=500, detail=f"Indexing failed: {exc}"
            ) from exc

    @app.delete("/api/index")
    def delete_index(
        service: SearchServiceProtocol = Depends(get_engine),
    ) -> dict[str, Any]:
        delete_fn = getattr(service, "delete_database", None)
        if not callable(delete_fn):
            raise HTTPException(
                status_code=501,
                detail="This search engine does not support deleting its database.",
            )
        try:
            freed_bytes = int(delete_fn() or 0)
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Failed to delete the search database")
            raise HTTPException(
                status_code=500, detail=f"Could not delete database: {exc}"
            ) from exc
        return {"deleted": True, "freed_bytes": freed_bytes}

    # ------------------------------------------------------------------- stats
    @app.get("/api/stats")
    def stats(service: SearchServiceProtocol = Depends(get_engine)):
        current = service.get_stats()
        if current is None:
            return {"indexed": False}
        return current

    # ------------------------------------------------------------------ search
    @app.get("/api/search", response_model=SearchResponse)
    def search(
        q: str = Query("", description="Words, quoted phrases, or -excluded terms"),
        limit: int = Query(20, description="Maximum hits to return (clamped 1-100)"),
        offset: int = Query(0, description="Hits to skip (>= 0)"),
        service: SearchServiceProtocol = Depends(get_engine),
    ) -> SearchResponse:
        clamped_limit = max(1, min(int(limit), 100))
        clamped_offset = max(0, int(offset))
        try:
            return service.search(q, limit=clamped_limit, offset=clamped_offset)
        except Exception as exc:  # pragma: no cover - the engine must not raise
            logger.exception("Search failed for query %r", q)
            return SearchResponse(
                query=q,
                total_hits=0,
                warning=f"Search failed safely without crashing: {exc}",
            )

    # ---------------------------------------------------------------- documents
    @app.get("/api/documents/{doc_id}", response_model=DocumentContent)
    def document(
        doc_id: int,
        service: SearchServiceProtocol = Depends(get_engine),
    ) -> DocumentContent:
        content = service.get_document(doc_id)
        if content is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        return content

    # ----------------------------------------------------------------- watcher
    @app.post("/api/watcher", response_model=WatcherState)
    def watcher(
        payload: WatcherRequest,
        service: SearchServiceProtocol = Depends(get_engine),
    ) -> WatcherState:
        indexed = service.get_stats() is not None
        if not indexed:
            if not payload.enabled:
                return WatcherState(watcher_active=False)
            raise HTTPException(
                status_code=409, detail="Index a folder before enabling the watcher."
            )
        if payload.enabled:
            try:
                active = service.start_watching()
            except Exception as exc:  # pragma: no cover - defensive
                logger.exception("Failed to start the watcher")
                raise HTTPException(
                    status_code=409, detail=f"Watcher could not start: {exc}"
                ) from exc
            if not active:
                raise HTTPException(
                    status_code=409,
                    detail="Watcher is unavailable for this folder.",
                )
            return WatcherState(watcher_active=True)
        service.stop_watching()
        return WatcherState(watcher_active=False)

    # ------------------------------------------------------------------- pages
    frontend_dir = FRONTEND_DIR
    if not frontend_dir.is_dir():
        cwd_frontend = Path.cwd() / "frontend"
        if cwd_frontend.is_dir():
            frontend_dir = cwd_frontend
    index_file = frontend_dir / "index.html"
    if frontend_dir.is_dir():
        app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

    @app.get("/", include_in_schema=False)
    def index_page():
        if not index_file.is_file():
            raise HTTPException(
                status_code=404,
                detail=f"frontend/index.html not found at {index_file}",
            )
        return FileResponse(index_file)

    return app


app = create_app()
