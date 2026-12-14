"""Centralized configuration and domain constants for auth-service."""
from __future__ import annotations

import os
from dataclasses import dataclass

# Domain constants (zero magic numbers)
DEFAULT_SERVICE_NAME = "auth-service"
DEFAULT_SERVICE_VERSION = "2.0.0"
DEFAULT_DATABASE_URL = "sqlite:///:memory:"

JWT_ALGORITHM = "HS256"
JWT_ABSOLUTE_TTL_HOURS = 8
DEFAULT_SESSION_INACTIVITY_MINUTES = 30
MAX_FAILED_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 15
RESET_TOKEN_TTL_MINUTES = 30
RESET_TOKEN_BYTES = 32
DEFAULT_BCRYPT_ROUNDS = 12
MIN_BCRYPT_ROUNDS = 4
MAX_BCRYPT_ROUNDS = 14
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_BYTES = 72
DNI_LENGTH = 8
PHONE_LENGTH = 9
DEFAULT_AUDIT_LIMIT = 100
MAX_AUDIT_LIMIT = 500
REQUEST_ID_HEX_LENGTH = 12

_DEV_SIGNING_FALLBACK = "dev-secret-local-only-not-for-prod"
_DEV_INTERNAL_FALLBACK = "dev-internal-token-local-only"


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(raw: str | None, default: int, *, minimum: int | None = None, maximum: int | None = None) -> int:
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        return default
    if minimum is not None:
        value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    app_env: str
    service_name: str
    service_version: str
    log_level: str
    database_url: str
    jwt_signing_key: str
    internal_service_token: str
    jwt_absolute_ttl_hours: int
    session_inactivity_minutes: int
    bcrypt_rounds: int
    expose_reset_token: bool
    admin_email: str
    admin_password: str | None
    admin_full_name: str
    admin_dni: str
    admin_phone: str


def load_settings() -> Settings:
    """Build immutable Settings from environment variables."""
    app_env = (os.getenv("APP_ENV") or os.getenv("ENVIRONMENT") or "development").strip().lower()
    is_production = app_env in {"prod", "production"}

    signing_key = os.getenv("JWT_SECRET_KEY", "").strip()
    if not signing_key:
        if is_production:
            raise RuntimeError("JWT_SECRET_KEY debe configurarse en entorno de producción")
        signing_key = _DEV_SIGNING_FALLBACK

    internal_token = os.getenv("INTERNAL_SERVICE_TOKEN", "").strip()
    if not internal_token:
        if is_production:
            raise RuntimeError("INTERNAL_SERVICE_TOKEN debe configurarse en entorno de producción")
        internal_token = _DEV_INTERNAL_FALLBACK

    admin_email = (
        os.getenv("ADMIN_EMAIL")
        or os.getenv("SEED_ADMIN_EMAIL")
        or "admin@ticketwave.pe"
    ).strip().lower()
    admin_password = (
        os.getenv("ADMIN_PASSWORD")
        or os.getenv("SEED_ADMIN_PASSWORD")
        or ""
    ).strip() or None
    admin_full_name = (
        os.getenv("ADMIN_FULL_NAME")
        or os.getenv("SEED_ADMIN_FULL_NAME")
        or "Administrador TicketWave"
    ).strip()
    admin_dni = (
        os.getenv("ADMIN_DNI")
        or os.getenv("SEED_ADMIN_DNI")
        or "00000001"
    ).strip()
    admin_phone = (
        os.getenv("ADMIN_PHONE")
        or os.getenv("SEED_ADMIN_PHONE")
        or "900000001"
    ).strip()

    return Settings(
        app_env=app_env,
        service_name=os.getenv("SERVICE_NAME", DEFAULT_SERVICE_NAME).strip() or DEFAULT_SERVICE_NAME,
        service_version=os.getenv("SERVICE_VERSION", DEFAULT_SERVICE_VERSION).strip() or DEFAULT_SERVICE_VERSION,
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO",
        database_url=os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL).strip() or DEFAULT_DATABASE_URL,
        jwt_signing_key=signing_key,
        internal_service_token=internal_token,
        jwt_absolute_ttl_hours=_parse_int(
            os.getenv("JWT_ABSOLUTE_TTL_HOURS"),
            JWT_ABSOLUTE_TTL_HOURS,
            minimum=1,
        ),
        session_inactivity_minutes=_parse_int(
            os.getenv("SESSION_INACTIVITY_MINUTES"),
            DEFAULT_SESSION_INACTIVITY_MINUTES,
            minimum=1,
        ),
        bcrypt_rounds=_parse_int(
            os.getenv("BCRYPT_ROUNDS"),
            DEFAULT_BCRYPT_ROUNDS,
            minimum=MIN_BCRYPT_ROUNDS,
            maximum=MAX_BCRYPT_ROUNDS,
        ),
        expose_reset_token=_parse_bool(os.getenv("EXPOSE_RESET_TOKEN"), default=True),
        admin_email=admin_email,
        admin_password=admin_password,
        admin_full_name=admin_full_name,
        admin_dni=admin_dni,
        admin_phone=admin_phone,
    )


settings = load_settings()
