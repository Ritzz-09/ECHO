from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api import (
    assistant,
    audit,
    auth,
    contradictions,
    dashboard,
    demo,
    evidence,
    gaps,
    graph,
    incidents,
    intelligence,
    reports,
    summary,
    timeline,
)
from app.core.config import get_settings
from app.database.base import Base
from app.database.session import engine
import app.models  # noqa: F401

logger = logging.getLogger("echo")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    logger.info("Starting %s in %s mode", settings.app_name, settings.env)
    Base.metadata.create_all(bind=engine)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="ECHO — Evidence Continuity & Holistic Online-Abuse Support",
        description=(
            "Cybercrime evidence reconstruction, cryptographic integrity verification, "
            "entity continuity graph, chronological timeline, and evidence gap intelligence API."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled error in ECHO backend: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal processing error occurred."},
        )

    @app.get("/health", tags=["Health"])
    @app.get("/api/health", tags=["Health"])
    def health_check():
        db_ok = False
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            db_ok = False
        return {
            "status": "ok" if db_ok else "degraded",
            "app": settings.app_name,
            "database": "connected" if db_ok else "unavailable",
            "llm_configured": bool(settings.llm_api_key.strip()),
        }

    app.include_router(auth.router, prefix="/api")
    app.include_router(dashboard.router, prefix="/api")
    app.include_router(incidents.router, prefix="/api")
    app.include_router(evidence.router, prefix="/api")
    app.include_router(graph.router, prefix="/api")
    app.include_router(timeline.router, prefix="/api")
    app.include_router(gaps.router, prefix="/api")
    app.include_router(summary.router, prefix="/api")
    app.include_router(reports.router, prefix="/api")
    app.include_router(audit.router, prefix="/api")
    app.include_router(demo.router, prefix="/api")
    app.include_router(contradictions.router, prefix="/api")
    app.include_router(assistant.router, prefix="/api")
    app.include_router(intelligence.router, prefix="/api")

    return app


app = create_app()
