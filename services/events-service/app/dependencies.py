"""FastAPI dependencies for authentication, RBAC, internal tokens, and clients."""
from __future__ import annotations

import hmac
from dataclasses import dataclass
from typing import Callable

import jwt
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.clients.auth_client import AuthClientProtocol, HttpAuthClient
from app.config import Settings, get_settings
from app.exceptions import ForbiddenError, UnauthorizedError
from app.logging_utils import request_id_ctx

VALID_ROLES = frozenset({"admin", "organizador", "validador", "comprador"})

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified actor extracted from JWT and remote session validation."""

    id: int
    role: str
    email: str
    full_name: str
    jti: str
    ip_address: str | None = None


def get_auth_client(settings: Settings = Depends(get_settings)) -> AuthClientProtocol:
    """Provide injectable auth-service client."""
    return HttpAuthClient(settings=settings)


def verify_internal_token(
    x_internal_token: str | None = Header(default=None, alias="X-Internal-Token"),
    settings: Settings = Depends(get_settings),
) -> None:
    """Validate X-Internal-Token using constant-time comparison."""
    if not x_internal_token or not hmac.compare_digest(
        x_internal_token, settings.internal_service_token
    ):
        raise ForbiddenError("Token interno inválido o ausente", error_code="INVALID_INTERNAL_TOKEN")


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> AuthenticatedUser:
    """Verify JWT signature/expiration and optionally validate session remotely."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Se requiere autenticación con token Bearer")

    token = credentials.credentials
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Token expirado") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Token JWT inválido") from exc

    sub = payload.get("sub")
    jti = payload.get("jti")
    role = payload.get("role")
    email = payload.get("email", "")
    full_name = payload.get("full_name", "")

    if sub is None or not jti or role not in VALID_ROLES:
        raise UnauthorizedError("Token JWT incompleto o con rol inválido")

    try:
        user_id = int(sub)
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Identificador de usuario inválido en token") from exc

    if settings.session_validation_mode == "remote":
        result = auth_client.validate_session(jti=str(jti), request_id=request_id_ctx.get())
        if not result.valid:
            raise UnauthorizedError("Sesión expirada por inactividad o cerrada")
        if result.user_id is not None:
            user_id = int(result.user_id)
        if result.role in VALID_ROLES:
            role = result.role
        if result.full_name:
            full_name = result.full_name
        if result.email:
            email = result.email

    client_ip = request.client.host if request.client else None
    return AuthenticatedUser(
        id=user_id,
        role=str(role),
        email=str(email),
        full_name=str(full_name),
        jti=str(jti),
        ip_address=client_ip,
    )


def require_roles(*allowed_roles: str) -> Callable[..., AuthenticatedUser]:
    """Dependency factory enforcing server-side RBAC."""

    allowed = frozenset(allowed_roles)

    def _checker(current_user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if current_user.role not in allowed:
            raise ForbiddenError("No cuenta con permisos suficientes para esta operación")
        return current_user

    return _checker
