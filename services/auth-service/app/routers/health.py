"""Kubernetes liveness and readiness probe routes (root + /api/auth prefix)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import check_db_connectivity, get_db
from app.logging_utils import log_json
from app.schemas import HealthResponse, ReadyResponse
from app.utils.time_utils import LIMA_TZ_NAME, format_lima_timestamp

router = APIRouter(tags=["Observabilidad"])


def _build_health_payload() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=settings.service_name,
        version=settings.service_version,
        timezone=LIMA_TZ_NAME,
        server_time=format_lima_timestamp(),
    )


def _check_readiness(db: Session) -> ReadyResponse | JSONResponse:
    try:
        check_db_connectivity(db)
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
def healthz() -> HealthResponse:
    return _build_health_payload()


@router.get("/readyz", response_model=ReadyResponse, summary="Readiness probe raíz (Kubernetes)")
def readyz(db: Session = Depends(get_db)) -> ReadyResponse | JSONResponse:
    return _check_readiness(db)


@router.get(
    "/api/auth/healthz",
    response_model=HealthResponse,
    summary="Liveness probe prefijado (Ingress/Gateway)",
)
def api_healthz() -> HealthResponse:
    return _build_health_payload()


@router.get(
    "/api/auth/readyz",
    response_model=ReadyResponse,
    summary="Readiness probe prefijado (Ingress/Gateway)",
)
def api_readyz(db: Session = Depends(get_db)) -> ReadyResponse | JSONResponse:
    return _check_readiness(db)
