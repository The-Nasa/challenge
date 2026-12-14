"""Cryptographic helpers: bcrypt passwords, JWT HS256, SHA-256 tokens, constant-time checks."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Any

import bcrypt
import jwt

from app.config import JWT_ALGORITHM, RESET_TOKEN_BYTES, Settings, settings
from app.utils.time_utils import utc_now


def hash_password(plain_password: str, *, rounds: int | None = None) -> str:
    """Hash a plaintext password using bcrypt with configured cost factor."""
    cost = rounds if rounds is not None else settings.bcrypt_rounds
    salt = bcrypt.gensalt(rounds=cost)
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def generate_reset_token() -> tuple[str, str]:
    """Generate a cryptographically secure reset token and its SHA-256 hex digest."""
    raw_token = secrets.token_urlsafe(RESET_TOKEN_BYTES)
    return raw_token, hash_reset_token(raw_token)


def hash_reset_token(raw_token: str) -> str:
    """Compute SHA-256 hexadecimal digest for a password reset token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    user_id: int,
    jti: str,
    role: str,
    email: str,
    full_name: str,
    cfg: Settings = settings,
) -> str:
    """Issue a signed HS256 JWT with mandatory TicketWave claims."""
    now = utc_now()
    expires_at = now + timedelta(hours=cfg.jwt_absolute_ttl_hours)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "jti": jti,
        "role": role,
        "email": email,
        "full_name": full_name,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(payload, cfg.jwt_signing_key, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str, *, cfg: Settings = settings) -> dict[str, Any]:
    """Decode and validate an HS256 JWT signature and expiration."""
    return jwt.decode(
        token,
        cfg.jwt_signing_key,
        algorithms=[JWT_ALGORITHM],
        options={"require": ["sub", "jti", "role", "exp", "iat"]},
    )


def is_valid_internal_token(provided_token: str | None, *, cfg: Settings = settings) -> bool:
    """Validate X-Internal-Token using constant-time digest comparison."""
    if not provided_token:
        return False
    return hmac.compare_digest(provided_token, cfg.internal_service_token)
