"""Environment-driven configuration for events-service."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

LIMA_TZ = ZoneInfo("America/Lima")
DEFAULT_MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
DEFAULT_HTTP_CONNECT_TIMEOUT = 3.0
DEFAULT_HTTP_READ_TIMEOUT = 8.0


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
    session_validation_mode: str
    upload_dir: Path
    max_upload_size_bytes: int
    log_level: str
    http_connect_timeout: float
    http_read_timeout: float


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached service settings."""
    return Settings(
        service_name=os.getenv("SERVICE_NAME", "events-service"),
        service_version=os.getenv("SERVICE_VERSION", "2.0.0"),
        database_url=os.getenv("DATABASE_URL", "sqlite:///:memory:"),
        jwt_secret_key=os.getenv("JWT_SECRET_KEY", "dev-secret-events"),
        jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256"),
        internal_service_token=os.getenv("INTERNAL_SERVICE_TOKEN", "dev-internal-token"),
        auth_service_url=os.getenv("AUTH_SERVICE_URL", "http://auth-service:8000").rstrip("/"),
        session_validation_mode=os.getenv("SESSION_VALIDATION_MODE", "remote").strip().lower(),
        upload_dir=Path(os.getenv("UPLOAD_DIR", "/data/uploads/events")),
        max_upload_size_bytes=int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(DEFAULT_MAX_UPLOAD_BYTES))),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        http_connect_timeout=float(os.getenv("HTTP_CONNECT_TIMEOUT", str(DEFAULT_HTTP_CONNECT_TIMEOUT))),
        http_read_timeout=float(os.getenv("HTTP_READ_TIMEOUT", str(DEFAULT_HTTP_READ_TIMEOUT))),
    )
