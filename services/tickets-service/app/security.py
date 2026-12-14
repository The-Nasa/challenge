"""JWT authentication, server-side session validation, RBAC, and X-Internal-Token guard."""
from __future__ import annotations

import hmac
from collections.abc import Callable
from dataclasses import dataclass

import jwt
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.clients.dependencies import get_auth_client
from app.clients.protocols import AuthClientProtocol
from app.config import load_settings
from app.exceptions import ForbiddenError, UnauthorizedError

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    """Authenticated caller identity extracted from JWT + session validation."""

    id: int
    email: str
    full_name: str
    role: str
    jti: str


def verify_internal_token(
    x_internal_token: str | None = Header(default=None, alias="X-Internal-Token"),
) -> None:
    """Protect /api/tickets/internal/* routes using constant-time token comparison."""
    cfg = load_settings()
    if not x_internal_token or not hmac.compare_digest(
        x_internal_token, cfg.internal_service_token
    ):
        raise ForbiddenError("Token interno inválido o ausente")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> CurrentUser:
    """Decode JWT HS256 and validate active/non-idle session against identity service."""
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Token de autenticación requerido")

    cfg = load_settings()
    token = credentials.credentials
    try:
        payload = jwt.decode(
            token,
            cfg.jwt_secret_key,
            algorithms=[cfg.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("El token de sesión ha expirado") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Token de autenticación inválido") from exc

    sub = payload.get("sub")
    jti = payload.get("jti")
    role = payload.get("role")
    email = payload.get("email")
    full_name = payload.get("full_name")

    if not sub or not jti or not role:
        raise UnauthorizedError("Token incompleto o inválido")

    try:
        user_id = int(sub)
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Identificador de usuario inválido en token") from exc

    if cfg.session_validation_mode == "remote":
        result = auth_client.validate_session(str(jti))
        if not result.valid:
            raise UnauthorizedError("Sesión expirada por inactividad o cerrada")
        if result.role:
            role = result.role
        if result.full_name:
            full_name = result.full_name
        if result.email:
            email = result.email

    return CurrentUser(
        id=user_id,
        email=str(email or ""),
        full_name=str(full_name or ""),
        role=str(role),
        jti=str(jti),
    )


def require_roles(*allowed_roles: str) -> Callable[[CurrentUser], CurrentUser]:
    """FastAPI dependency enforcing server-side RBAC (RF-04)."""

    def _checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed_roles:
            raise ForbiddenError("No tiene permisos suficientes para acceder a este recurso")
        return user

    return _checker
