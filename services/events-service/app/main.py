"""FastAPI entrypoint for TicketWave events-service."""
from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db
from app.exceptions import register_exception_handlers
from app.logging_utils import log_json, request_id_ctx
from app.routers import events, health, internal, public, zones


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    init_db()
    try:
        settings.upload_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        log_json("WARNING", "upload_dir_init_warning", path=str(settings.upload_dir), error=str(exc))
    log_json("INFO", "service_started", version=settings.service_version)
    yield
    log_json("INFO", "service_stopped")


def create_app() -> FastAPI:
    """Create and configure the isolated events-service FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title=f"TicketWave — {settings.service_name}",
        version=settings.service_version,
        description="Microservicio de catálogo público/privado de eventos, zonas y control atómico de aforo.",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def structured_logging_middleware(request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        token = request_id_ctx.set(req_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(token)
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = req_id
        log_json(
            "INFO",
            "http_request",
            request_id=req_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            latency_ms=latency_ms,
        )
        return response

    register_exception_handlers(application)

    # Mount static/prefixed routers BEFORE parameterized /api/events/{event_id}
    application.include_router(health.router)
    application.include_router(public.router)
    application.include_router(internal.router)
    application.include_router(events.router)
    application.include_router(zones.router)

    return application


app = create_app()
