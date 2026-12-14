"""Kubernetes and Ingress liveness/readiness probes."""
from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import check_database_connection
from app.logging_utils import log_json
from app.schemas import HealthResponse, ReadyResponse
from app.utils.time_utils import format_datetime_seconds_pe, now_lima

router = APIRouter(tags=["Observabilidad"])


def _health_payload() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=settings.service_name,
        version=settings.service_version,
        timezone="America/Lima",
        server_time=format_datetime_seconds_pe(now_lima()),
    )


def _ready_response():
    try:
        check_database_connection()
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
    return _health_payload()


@router.get("/readyz", response_model=ReadyResponse, summary="Readiness probe raíz (Kubernetes)")
def readyz():
    return _ready_response()


@router.get(
    "/api/payments/healthz",
    response_model=HealthResponse,
    summary="Liveness probe prefijado (Ingress/Gateway)",
)
def api_healthz() -> HealthResponse:
    return _health_payload()


@router.get(
    "/api/payments/readyz",
    response_model=ReadyResponse,
    summary="Readiness probe prefijado (Ingress/Gateway)",
)
def api_readyz():
    return _ready_response()
