"""Runtime configuration and domain constants for tickets-service."""
from __future__ import annotations

import os
from dataclasses import dataclass
from zoneinfo import ZoneInfo

LIMA_TZ = ZoneInfo("America/Lima")
TIMEZONE_NAME = "America/Lima"

# Domain statuses
ORDER_STATUS_PENDING = "pendiente_pago"
ORDER_STATUS_PAID = "pagada"
ORDER_STATUS_EXPIRED = "expirada"
ORDER_STATUS_CANCELLED = "cancelada"
ORDER_STATUS_REFUNDED = "reembolsada"

TICKET_STATUS_ISSUED = "emitido"
TICKET_STATUS_USED = "usado"
TICKET_STATUS_REFUNDED = "reembolsado"
TICKET_STATUS_CANCELLED = "cancelado"

CHECKIN_DECISION_VALID = "VALIDO"
CHECKIN_DECISION_REJECTED = "RECHAZADO"

CHECKIN_REASON_REGISTERED = "INGRESO_REGISTRADO"
CHECKIN_REASON_ALREADY_USED = "YA_USADO"
CHECKIN_REASON_REFUNDED = "REEMBOLSADO"
CHECKIN_REASON_CANCELLED = "CANCELADO"
CHECKIN_REASON_INVALID = "INVALIDO"
CHECKIN_REASON_OTHER_EVENT = "OTRO_EVENTO"

# RBAC roles
ROLE_ADMIN = "admin"
ROLE_ORGANIZER = "organizador"
ROLE_VALIDATOR = "validador"
ROLE_BUYER = "comprador"

# HTTP inter-service timeout defaults
HTTP_CONNECT_TIMEOUT_SECONDS = 3.0
HTTP_READ_TIMEOUT_SECONDS = 8.0


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings loaded from environment variables."""

    service_name: str
    service_version: str
    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str
    internal_service_token: str
    auth_service_url: str
    events_service_url: str
    payments_service_url: str
    reservation_ttl_minutes: int
    session_validation_mode: str
    enable_expiration_worker: bool
    expiration_worker_interval_seconds: int
    log_level: str


def load_settings() -> Settings:
    """Load current settings from environment variables."""
    return Settings(
        service_name=os.getenv("SERVICE_NAME", "tickets-service"),
        service_version=os.getenv("SERVICE_VERSION", "2.0.0"),
        database_url=os.getenv("DATABASE_URL", "sqlite:///:memory:"),
        jwt_secret_key=os.getenv("JWT_SECRET_KEY", "dev-secret-change-me"),
        jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256"),
        internal_service_token=os.getenv("INTERNAL_SERVICE_TOKEN", "dev-internal-token"),
        auth_service_url=os.getenv("AUTH_SERVICE_URL", "http://auth-service:8000").rstrip("/"),
        events_service_url=os.getenv("EVENTS_SERVICE_URL", "http://events-service:8000").rstrip("/"),
        payments_service_url=os.getenv("PAYMENTS_SERVICE_URL", "http://payments-analytics-service:8000").rstrip("/"),
        reservation_ttl_minutes=int(os.getenv("RESERVATION_TTL_MINUTES", "15")),
        session_validation_mode=os.getenv("SESSION_VALIDATION_MODE", "remote").strip().lower(),
        enable_expiration_worker=os.getenv("ENABLE_EXPIRATION_WORKER", "false").strip().lower() == "true",
        expiration_worker_interval_seconds=int(os.getenv("EXPIRATION_WORKER_INTERVAL_SECONDS", "60")),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )


settings = load_settings()
