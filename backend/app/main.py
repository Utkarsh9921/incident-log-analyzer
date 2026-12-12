"""FastAPI application entrypoint."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import get_settings
from app.services.history_store import HistoryStore


def create_app() -> FastAPI:
    settings = get_settings()
    # Initialize SQLite schema on startup
    HistoryStore(settings.database_path)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Preprocesses raw application/server logs to remove duplicates, group patterns, "
            "extract timelines, reduce LLM tokens, and generate ranked root cause hypotheses."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)
    return app


app = create_app()
