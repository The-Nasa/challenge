"""Kubernetes liveness (/healthz) and readiness (/readyz) probes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import TIMEZONE_NAME, load_settings
from app.database import get_db
from app.logging_utils import log_json
from app.schemas import HealthResponse, ReadyResponse
from app.utils.time_utils import format_ddmmyyyy_hms, now_lima

router = APIRouter(tags=["Observabilidad"])


def _build_health() -> HealthResponse:
    cfg = load_settings()
    return HealthResponse(
        status="ok",
        service=cfg.service_name,
        version=cfg.service_version,
        timezone=TIMEZONE_NAME,
        server_time=format_ddmmyyyy_hms(now_lima()),
    )


def _check_ready(db: Session) -> ReadyResponse | JSONResponse:
    cfg = load_settings()
    try:
        db.execute(text("SELECT 1"))
        return ReadyResponse(
            status="ready",
            service=cfg.service_name,
            database="connected",
        )
    except Exception as exc:
        log_json("ERROR", "readiness_failed", error=str(exc))
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "service": cfg.service_name,
                "database": "disconnected",
            },
        )


@router.get("/healthz", response_model=HealthResponse, summary="Liveness probe raíz (Kubernetes)")
def healthz() -> HealthResponse:
    return _build_health()


@router.get("/readyz", response_model=ReadyResponse, summary="Readiness probe raíz (Kubernetes)")
def readyz(db: Session = Depends(get_db)):
    return _check_ready(db)


@router.get(
    "/api/tickets/healthz",
    response_model=HealthResponse,
    summary="Liveness probe prefijado (Ingress/Gateway)",
)
def api_healthz() -> HealthResponse:
    return _build_health()


@router.get(
    "/api/tickets/readyz",
    response_model=ReadyResponse,
    summary="Readiness probe prefijado (Ingress/Gateway)",
)
def api_readyz(db: Session = Depends(get_db)):
    return _check_ready(db)
