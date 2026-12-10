import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api import admin, auth, chat, compare, feedback, laws, sources, union
from app.core.config import settings
from app.core.database import engine
from app.core.logging import setup_logging

setup_logging()
log = logging.getLogger("sheria")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.is_production and settings.jwt_secret in ("change-me-in-env", "", "change-me"):
        raise RuntimeError("JWT_SECRET must be set to a long random value in production")
    if settings.llm_provider == "mock":
        log.warning("LLM_PROVIDER=mock: answers are extractive demos, not real model output")
    if settings.embedding_provider == "hash":
        log.warning("EMBEDDING_PROVIDER=hash: retrieval is lexical-only (development use)")
    yield


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan, docs_url=None if settings.is_production else "/docs", redoc_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


for r in (auth.router, chat.router, laws.router, sources.router, compare.router, union.router, feedback.router, admin.router):
    app.include_router(r)


@app.get("/health", tags=["system"])
def health():
    db_ok = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:  # noqa: BLE001
        pass
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
    }
