"""FastAPI security and RBAC dependencies (Dependency Inversion)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import jwt
from fastapi import Depends, Request, Security
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import AppException
from app.models import User
from app.schemas import UserRole
from app.security import decode_access_token, is_valid_internal_token
from app.services.auth_service import AuthDomainService

bearer_scheme = HTTPBearer(auto_error=False)
internal_token_header = APIKeyHeader(name="X-Internal-Token", auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    """Authenticated request context extracted from JWT + server session."""

    user: User
    jti: str


def get_client_ip(request: Request) -> str | None:
    """Extract best-effort client IP address from headers or socket peer."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client and request.client.host:
        return request.client.host[:64]
    return None


def get_current_auth_context(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    """Validate Bearer JWT and active non-expired server session (RF-02)."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AppException(
            status_code=401,
            detail="Autenticación requerida",
            code="UNAUTHORIZED",
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise AppException(
            status_code=401,
            detail="Token expirado. Inicia sesión nuevamente.",
            code="TOKEN_EXPIRED",
        ) from exc
    except jwt.PyJWTError as exc:
        raise AppException(
            status_code=401,
            detail="Token de autenticación inválido",
            code="INVALID_TOKEN",
        ) from exc

    jti = str(payload.get("jti", "")).strip()
    if not jti:
        raise AppException(
            status_code=401,
            detail="Token de autenticación inválido",
            code="INVALID_TOKEN",
        )

    validation, user = AuthDomainService.validate_session(db, jti)
    if not validation.valid or user is None:
        raise AppException(
            status_code=401,
            detail="Sesión expirada por inactividad o cerrada",
            code=(validation.reason or "SESSION_INVALID").upper(),
        )

    return AuthContext(user=user, jti=jti)


def get_current_user(auth_ctx: AuthContext = Depends(get_current_auth_context)) -> User:
    """Return the authenticated User entity."""
    return auth_ctx.user


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    """Dependency factory enforcing server-side RBAC (RF-04)."""
    allowed_values = {role.value for role in allowed_roles}

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_values:
            raise AppException(
                status_code=403,
                detail="No tienes permisos suficientes para realizar esta acción",
                code="FORBIDDEN",
            )
        return current_user

    return _checker


def verify_internal_token(
    x_internal_token: str | None = Security(internal_token_header),
) -> None:
    """Enforce constant-time X-Internal-Token validation on /internal/* endpoints."""
    if not is_valid_internal_token(x_internal_token):
        raise AppException(
            status_code=403,
            detail="Token interno inválido o ausente",
            code="INVALID_INTERNAL_TOKEN",
        )
