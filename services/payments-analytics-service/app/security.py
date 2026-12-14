"""JWT authentication, remote/local session validation, RBAC, and X-Internal-Token guard."""
from __future__ import annotations

import hmac
import os
from dataclasses import dataclass
from typing import Callable

import jwt
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.clients.protocols import AuthGateway
from app.config import settings
from app.exceptions import ForbiddenError, UnauthorizedError

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: int
    role: str
    email: str
    full_name: str
    jti: str


def get_auth_client() -> AuthGateway:
    """FastAPI dependency provider for AuthGateway (overrideable in unit tests)."""
    from app.clients.auth_client import AuthClient

    return AuthClient()


def verify_internal_token(
    x_internal_token: str | None = Header(default=None, alias="X-Internal-Token"),
) -> None:
    """Validate X-Internal-Token using constant-time comparison."""
    expected = os.getenv("INTERNAL_SERVICE_TOKEN", settings.internal_service_token)
    if not x_internal_token or not hmac.compare_digest(x_internal_token, expected):
        raise ForbiddenError("Token interno inválido o ausente")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    auth_client: AuthGateway = Depends(get_auth_client),
) -> CurrentUser:
    """Decode JWT HS256 and enforce active server-side session when in remote mode."""
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Credenciales de autenticación requeridas")

    secret_key = os.getenv("JWT_SECRET_KEY", settings.jwt_secret_key)
    algorithm = os.getenv("JWT_ALGORITHM", settings.jwt_algorithm)

    try:
        payload = jwt.decode(credentials.credentials, secret_key, algorithms=[algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("El token ha expirado") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Token de autenticación inválido") from exc

    sub = payload.get("sub")
    jti = payload.get("jti")
    role = payload.get("role")
    email = payload.get("email", "")
    full_name = payload.get("full_name", "")

    if sub is None or not jti or not role:
        raise UnauthorizedError("Token incompleto o mal formado")

    try:
        user_id = int(sub)
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Identificador de usuario inválido en token") from exc

    mode = os.getenv("SESSION_VALIDATION_MODE", settings.session_validation_mode).strip().lower()
    if mode != "local_jwt_only":
        validation = auth_client.validate_session(str(jti))
        if not validation.get("valid"):
            raise UnauthorizedError("Sesión expirada por inactividad o cerrada")
        user_id = int(validation.get("user_id") or user_id)
        role = str(validation.get("role") or role)
        email = str(validation.get("email") or email)
        full_name = str(validation.get("full_name") or full_name)

    return CurrentUser(
        id=user_id,
        role=str(role),
        email=str(email),
        full_name=str(full_name),
        jti=str(jti),
    )


def require_roles(*allowed_roles: str) -> Callable[..., CurrentUser]:
    """Server-side RBAC dependency factory (RF-04)."""

    def _checker(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current_user.role not in allowed_roles:
            raise ForbiddenError("No tiene permisos para acceder a este recurso")
        return current_user

    return _checker
