"""FastAPI entrypoint for TicketWave auth-service."""
from __future__ import annotations

import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response

from app.config import REQUEST_ID_HEX_LENGTH, settings
from app.database import SessionLocal, init_db
from app.exceptions import register_exception_handlers
from app.logging_utils import log_json
from app.routers import audit, auth, health, internal, users
from app.services.auth_service import AuthDomainService


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize auth_db schema and seed initial admin idempotently on startup."""
    init_db()
    with SessionLocal() as db:
        AuthDomainService.seed_initial_admin(db)
    log_json("INFO", "service_started", version=settings.service_version)
    yield
    log_json("INFO", "service_stopped")


def create_app() -> FastAPI:
    """Application factory for auth-service."""
    application = FastAPI(
        title=f"TicketWave — {settings.service_name}",
        version=settings.service_version,
        description=(
            "Microservicio de identidad, autenticación JWT + sesiones con inactividad, "
            "RBAC, gestión de usuarios y auditoría transversal."
        ),
        lifespan=lifespan,
    )

    register_exception_handlers(application)

    @application.middleware("http")
    async def structured_logging_middleware(request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:REQUEST_ID_HEX_LENGTH]
        start = time.perf_counter()
        response = await call_next(request)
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

    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(users.router)
    application.include_router(audit.router)
    application.include_router(internal.router)

    return application


app = create_app()
