from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Optional


class AppException(Exception):
    """Excepción de dominio con código HTTP y código de error estructurado."""

    def __init__(self, status_code: int, detail: str, code: Optional[str] = None) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.code = code


def _default_data_dir() -> Path:
    env_dir = os.getenv("DATA_DIR")
    if env_dir:
        return Path(env_dir)
    # Local fallback inside app/data (gitignored)
    return Path(__file__).resolve().parents[2] / "data"


def _default_database_url(data_dir: Path) -> str:
    env_url = os.getenv("DATABASE_URL")
    if env_url:
        return env_url
    db_file = (data_dir / "pension.db").resolve()
    return f"sqlite:///{db_file.as_posix()}"


def _default_static_dir() -> Path:
    env_static = os.getenv("STATIC_DIR")
    if env_static:
        return Path(env_static)
    backend_static = Path(__file__).resolve().parents[1] / "static"
    if backend_static.exists():
        return backend_static
    frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    return frontend_dist


def _resolve_jwt_secret() -> str:
    raw = os.getenv("JWT_SECRET_KEY", "").strip()
    if raw and raw != "CAMBIAR_POR_SECRETO_ALEATORIO_MIN_32_CHARS":
        return raw
    return secrets.token_hex(32)


class Settings:
    """Configuración de la aplicación cargada desde variables de entorno."""

    def __init__(self) -> None:
        self.app_version: str = "1.0.0"
        self.app_env: str = os.getenv("APP_ENV", "development")
        self.app_public_url: str = os.getenv("APP_PUBLIC_URL", "http://localhost:8000").rstrip("/")
        self.data_dir: Path = _default_data_dir()
        self.database_url: str = _default_database_url(self.data_dir)
        self.static_dir: Path = _default_static_dir()

        self.jwt_secret_key: str = _resolve_jwt_secret()
        self.jwt_algorithm: str = "HS256"
        self.jwt_absolute_hours: int = int(os.getenv("JWT_ABSOLUTE_HOURS", "8"))
        self.session_inactivity_minutes: int = int(os.getenv("SESSION_INACTIVITY_MINUTES", "30"))
        self.login_max_attempts: int = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
        self.login_lockout_minutes: int = int(os.getenv("LOGIN_LOCKOUT_MINUTES", "15"))
        self.reset_token_expire_minutes: int = int(os.getenv("RESET_TOKEN_EXPIRE_MINUTES", "30"))
        self.timezone: str = os.getenv("TIMEZONE", "America/Lima")

        # Seed inicial (solo si users está vacía)
        self.seed_admin_email: str = os.getenv("SEED_ADMIN_EMAIL", "admin@pension.local").strip().lower()
        self.seed_admin_password: str = os.getenv("SEED_ADMIN_PASSWORD", "Admin123!")
        self.seed_admin_name: str = os.getenv("SEED_ADMIN_NAME", "Administrador Principal")

        # SMTP opcional para RF-03
        self.smtp_host: str = os.getenv("SMTP_HOST", "").strip()
        self.smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user: str = os.getenv("SMTP_USER", "").strip()
        self.smtp_pass: str = os.getenv("SMTP_PASS", "").strip()
        self.smtp_from: str = os.getenv("SMTP_FROM", "no-reply@pension.local").strip()

        # Backups automáticos (RF-51)
        self.backup_enabled: bool = os.getenv("BACKUP_ENABLED", "true").strip().lower() in ("true", "1", "yes")
        self.backup_hour_lima: int = int(os.getenv("BACKUP_HOUR_LIMA", "2"))
        self.backup_retention_days: int = int(os.getenv("BACKUP_RETENTION_DAYS", "14"))

    @property
    def vouchers_dir(self) -> Path:
        return self.data_dir / "uploads" / "vouchers"

    @property
    def logos_dir(self) -> Path:
        return self.data_dir / "uploads" / "logos"

    @property
    def backups_dir(self) -> Path:
        return self.data_dir / "backups"

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.vouchers_dir.mkdir(parents=True, exist_ok=True)
        self.logos_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
