"""FastAPI entrypoint for TicketWave payments-analytics-service."""
from __future__ import annotations

import os
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import init_db
from app.exceptions import DomainError
from app.logging_utils import log_json, request_id_ctx
from app.routers import (
    coupons,
    dashboard,
    health,
    internal,
    media,
    payments,
    reports,
    settings as settings_router,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    upload_dir = Path(os.getenv("UPLOAD_DIR", str(settings.upload_dir)))
    try:
        upload_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        log_json("WARNING", "upload_dir_init_skipped", path=str(upload_dir), error=str(exc))
    init_db()
    log_json("INFO", "service_started", version=settings.service_version)
    yield
    log_json("INFO", "service_stopping")


app = FastAPI(
    title="TicketWave — payments-analytics-service",
    version=settings.service_version,
    description=(
        "Microservicio de pagos (Yape/Plin/tarjeta/transferencia), vouchers, boletas PDF, "
        "cupones, reembolsos, dashboard de 6 meses, reportes Excel/PDF y configuración comercial."
    ),
    lifespan=lifespan,
)


@app.exception_handler(DomainError)
async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.middleware("http")
async def structured_logging_middleware(request: Request, call_next) -> Response:
    req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    token = request_id_ctx.set(req_id)
    start = time.perf_counter()
    try:
        response = await call_next(request)
    finally:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        request_id_ctx.reset(token)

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


# Register static / prefixed sub-routers BEFORE /{payment_id} routes
app.include_router(health.router)
app.include_router(media.router)
app.include_router(coupons.router)
app.include_router(dashboard.router)
app.include_router(reports.router)
app.include_router(settings_router.router)
app.include_router(internal.router)
app.include_router(payments.router)
