"""Liveness and readiness probes (root Kubernetes + prefixed Gateway/Ingress)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import check_db_connection, get_db
from app.logging_utils import log_json
from app.schemas import HealthResponse, ReadyResponse
from app.utils.time_utils import format_peru_datetime, now_lima

router = APIRouter(tags=["Observabilidad"])


def _build_health(settings: Settings) -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=settings.service_name,
        version=settings.service_version,
        timezone="America/Lima",
        server_time=format_peru_datetime(now_lima()),
    )


def _check_ready(db: Session, settings: Settings) -> ReadyResponse | JSONResponse:
    try:
        check_db_connection(db)
        return ReadyResponse(
            status="ready",
            service=settings.service_name,
            database="connected",
        )
    except Exception as exc:
        log_json("ERROR", "readiness_failed", error=str(exc))
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "service": settings.service_name,
                "database": "disconnected",
            },
        )


@router.get("/healthz", response_model=HealthResponse, summary="Liveness probe raíz (Kubernetes)")
def healthz(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return _build_health(settings)


@router.get(
    "/readyz",
    response_model=ReadyResponse,
    summary="Readiness probe raíz (Kubernetes)",
)
def readyz(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ReadyResponse | JSONResponse:
    return _check_ready(db, settings)


@router.get(
    "/api/events/healthz",
    response_model=HealthResponse,
    summary="Liveness probe prefijado (Ingress/Gateway)",
)
def api_healthz(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return _build_health(settings)


@router.get(
    "/api/events/readyz",
    response_model=ReadyResponse,
    summary="Readiness probe prefijado (Ingress/Gateway)",
)
def api_readyz(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ReadyResponse | JSONResponse:
    return _check_ready(db, settings)
