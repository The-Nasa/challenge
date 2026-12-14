"""Golden Template FastAPI entrypoint for TicketWave microservices."""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, text

SERVICE_NAME = os.getenv("SERVICE_NAME", "template-service")
SERVICE_VERSION = os.getenv("SERVICE_VERSION", "1.0.0")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///:memory:")
LIMA_TZ = ZoneInfo("America/Lima")

logger = logging.getLogger(SERVICE_NAME)
handler = logging.StreamHandler()
logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
if not logger.handlers:
    logger.addHandler(handler)


def log_json(level: str, event: str, **fields) -> None:
    payload = {
        "timestamp": datetime.now(LIMA_TZ).isoformat(),
        "level": level,
        "service": SERVICE_NAME,
        "event": event,
        **fields,
    }
    getattr(logger, level.lower(), logger.info)(json.dumps(payload, ensure_ascii=False))


engine_kwargs = {"connect_args": {"check_same_thread": False}} if DATABASE_URL.startswith("sqlite") else {"pool_pre_ping": True}
engine = create_engine(DATABASE_URL, **engine_kwargs)

app = FastAPI(
    title=f"TicketWave — {SERVICE_NAME}",
    version=SERVICE_VERSION,
)


@app.middleware("http")
async def structured_logging_middleware(request: Request, call_next) -> Response:
    req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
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


@app.get("/healthz", tags=["Observabilidad"])
def healthz() -> dict:
    """Kubernetes liveness probe."""
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "version": SERVICE_VERSION,
        "timezone": "America/Lima",
        "server_time": datetime.now(LIMA_TZ).strftime("%d/%m/%Y %H:%M:%S"),
    }


@app.get("/readyz", tags=["Observabilidad"])
def readyz():
    """Kubernetes readiness probe — verifies isolated database connectivity."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ready", "service": SERVICE_NAME, "database": "connected"}
    except Exception as exc:
        log_json("ERROR", "readiness_failed", error=str(exc))
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "service": SERVICE_NAME, "database": "disconnected"},
        )
