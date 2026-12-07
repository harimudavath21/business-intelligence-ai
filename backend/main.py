"""FastAPI application entrypoint with lifecycle, CORS, logging, and routers."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from backend.routes.auth import router as auth_router
from backend.routes.businesses import router as businesses_router
from backend.routes.dashboard import router as dashboard_router
from backend.routes.data import router as data_router
from backend.routes.forecast import router as forecast_router
from backend.routes.inventory import router as inventory_router
from backend.routes.products import router as products_router
from backend.routes.reports import router as reports_router
from backend.routes.sales import router as sales_router
from config.logging_config import setup_logging
from config.settings import get_settings
from database.connection import engine, init_database

settings = get_settings()
setup_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema on startup."""
    init_database()
    logger.info("FastAPI backend initialized (%s)", settings.APP_ENV)
    yield


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    description="Real-Time Business Intelligence, Inventory Intelligence & AI Sales Forecasting API",
    version="1.0.0",
    lifespan=lifespan,
)


class StripApiPrefixMiddleware:
    """Allow requests prefixed with /api (e.g. Vercel rewrites) to match root routes."""

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            path = scope.get("path", "")
            if path == "/api" or path.startswith("/api/"):
                scope = dict(scope)
                scope["path"] = path[4:] or "/"
        await self.asgi_app(scope, receive, send)


app.add_middleware(StripApiPrefixMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_timing_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    logger.info(
        "%s %s -> %s (%.1fms)",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled backend exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal server error occurred."},
    )


@app.get("/health", tags=["Health"])
def health_check():
    """Liveness probe."""
    return {"status": "ok", "app": settings.APP_NAME}


@app.get("/ready", tags=["Health"])
def readiness_check():
    """Readiness probe verifying database connectivity."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected"}


app.include_router(auth_router)
app.include_router(businesses_router)
app.include_router(dashboard_router)
app.include_router(sales_router)
app.include_router(products_router)
app.include_router(inventory_router)
app.include_router(forecast_router)
app.include_router(data_router)
app.include_router(reports_router)
