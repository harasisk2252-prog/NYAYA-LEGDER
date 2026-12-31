from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy import text

from . import models  # noqa: F401 - registers ORM tables with Base.metadata
from .api import router
from .config import Settings
from .db import Base, build_engine, build_session_factory


logger = logging.getLogger("nyaya.api")


def create_app(
    settings: Settings | None = None,
    *,
    database_url: str | None = None,
    create_schema: bool | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.validate()
    if create_schema is None:
        create_schema = settings.auto_create_schema
    engine = build_engine(database_url or settings.database_url)
    if create_schema:
        Base.metadata.create_all(engine)

    app = FastAPI(
        title="NYAYA Ledger API",
        summary="Evidence-backed financial intelligence for Indian MSMEs",
        version="0.1.0",
        description=(
            "Financial records and deterministic ledger operations for an organization. "
            "This API is a decision-support system and does not initiate payments or provide legal conclusions."
        ),
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = build_session_factory(engine)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Organization-ID"],
    )
    app.include_router(router)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
        return response

    @app.exception_handler(IntegrityError)
    async def database_conflict(_request: Request, exc: IntegrityError):
        logger.info("Database constraint rejected a write", exc_info=exc)
        return JSONResponse(status_code=409, content={"detail": "The record conflicts with existing financial data"})

    @app.get("/health/live", tags=["operations"])
    def live():
        return {"status": "ok"}

    @app.get("/health/ready", tags=["operations"])
    def ready():
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}

    return app


app = create_app()
