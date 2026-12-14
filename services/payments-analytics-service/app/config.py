"""Configuration and domain constants for payments-analytics-service."""
from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

LIMA_TZ = ZoneInfo("America/Lima")
CURRENCY_SYMBOL = "S/"
RECEIPT_SERIES_PREFIX = "B001"
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
HTTP_CONNECT_TIMEOUT_SECONDS = 3.0
HTTP_READ_TIMEOUT_SECONDS = 8.0
DECIMAL_QUANT = Decimal("0.01")

PAYMENT_METHODS = ("yape", "plin", "tarjeta", "transferencia")
PAYMENT_STATUS_CONFIRMED = "confirmado"
PAYMENT_STATUS_REFUNDED = "reembolsado"
COUPON_TYPE_PERCENTAGE = "percentage"
COUPON_TYPE_FIXED = "fixed"

DEFAULT_BUSINESS_NAME = "TicketWave Perú"
DEFAULT_RUC = "20601234567"
DEFAULT_PHONE = "999888777"
DEFAULT_ADDRESS = "Av. Javier Prado Este 1234, Lima"
DEFAULT_SUPPORT_EMAIL = "soporte@ticketwave.pe"


@dataclass(frozen=True)
class Settings:
    service_name: str
    service_version: str
    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str
    internal_service_token: str
    auth_service_url: str
    tickets_service_url: str
    events_service_url: str
    session_validation_mode: str
    upload_dir: Path
    log_level: str


def load_settings() -> Settings:
    """Load runtime configuration exclusively from environment variables."""
    return Settings(
        service_name=os.getenv("SERVICE_NAME", "payments-analytics-service"),
        service_version=os.getenv("SERVICE_VERSION", "2.0.0"),
        database_url=os.getenv("DATABASE_URL", "sqlite:///:memory:"),
        jwt_secret_key=os.getenv("JWT_SECRET_KEY", "dev-secret-change-me"),
        jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256"),
        internal_service_token=os.getenv("INTERNAL_SERVICE_TOKEN", "dev-internal-token"),
        auth_service_url=os.getenv("AUTH_SERVICE_URL", "http://auth-service:8000").rstrip("/"),
        tickets_service_url=os.getenv("TICKETS_SERVICE_URL", "http://tickets-service:8000").rstrip("/"),
        events_service_url=os.getenv("EVENTS_SERVICE_URL", "http://events-service:8000").rstrip("/"),
        session_validation_mode=os.getenv("SESSION_VALIDATION_MODE", "remote").strip().lower(),
        upload_dir=Path(os.getenv("UPLOAD_DIR", "/data/uploads/payments")),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )


settings = load_settings()
