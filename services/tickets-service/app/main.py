"""FastAPI entrypoint for TicketWave tickets-service."""
from __future__ import annotations

import asyncio
import contextlib
import time
import uuid
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.clients.http_clients import HttpEventsClient
from app.config import load_settings
from app.database import SessionLocal, init_db
from app.exceptions import DomainError
from app.logging_utils import log_json, request_id_ctx
from app.routers import checkin, health, internal, orders, tickets
from app.services.order_service import expire_stale_orders


async def _background_expiration_loop(interval_seconds: int) -> None:
    """Periodically sweep expired pendiente_pago orders and release seats (RF-17)."""
    events_client = HttpEventsClient()
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            with SessionLocal() as db:
                summary = expire_stale_orders(db=db, events_client=events_client)
                if summary.expired_orders_count > 0:
                    log_json(
                        "INFO",
                        "background_orders_expired",
                        expired_orders_count=summary.expired_orders_count,
                        released_seats_count=summary.released_seats_count,
                    )
        except Exception as exc:
            log_json("WARNING", "background_expiration_error", error=str(exc))


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize tickets_db tables and optional background reservation expiration loop."""
    init_db()
    cfg = load_settings()
    worker_task: asyncio.Task | None = None
    if cfg.enable_expiration_worker:
        worker_task = asyncio.create_task(
            _background_expiration_loop(cfg.expiration_worker_interval_seconds)
        )
    try:
        yield
    finally:
        if worker_task is not None:
            worker_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await worker_task


def create_app() -> FastAPI:
    """Create and configure the tickets-service FastAPI application."""
    cfg = load_settings()
    application = FastAPI(
        title="TicketWave — tickets-service",
        version=cfg.service_version,
        description=(
            "Microservicio de órdenes de compra, reserva temporal (15 min), "
            "emisión de tickets PDF/QR y control de acceso en puerta."
        ),
        lifespan=lifespan,
    )

    @application.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
        body = {"detail": exc.message, "error_code": exc.error_code}
        if exc.extra:
            body.update(exc.extra)
        return JSONResponse(status_code=exc.status_code, content=body)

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

    # Route registration order matters: static prefixes MUST precede /{ticket_id}
    application.include_router(health.router)
    application.include_router(orders.router)
    application.include_router(checkin.router)
    application.include_router(internal.router)
    application.include_router(tickets.router)

    return application


app = create_app()
