"""Injectable HTTP client for auth-service session validation and audit logging."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx

from app.config import Settings
from app.exceptions import ServiceUnavailableError
from app.logging_utils import log_json, request_id_ctx


@dataclass(frozen=True)
class SessionValidationResult:
    """Result returned by auth-service /api/auth/internal/sessions/validate."""

    valid: bool
    user_id: int | None = None
    role: str | None = None
    full_name: str | None = None
    email: str | None = None
    reason: str | None = None


@dataclass(frozen=True)
class AuditLogEntry:
    """Audit event payload forwarded to auth-service /api/auth/internal/audit-logs."""

    action: str
    entity_type: str
    entity_id: str | None = None
    actor_user_id: int | None = None
    actor_email: str | None = None
    actor_role: str | None = None
    details: str | None = None
    ip_address: str | None = None


@dataclass(frozen=True)
class BasicUserInfo:
    """Minimal user info fetched from auth-service when assigning organizer_id."""

    id: int
    full_name: str
    email: str
    role: str


class AuthClientProtocol(Protocol):
    """Abstract contract for communicating with auth-service (DIP)."""

    def validate_session(self, jti: str, request_id: str | None = None) -> SessionValidationResult:
        ...

    def emit_audit_log(self, entry: AuditLogEntry, request_id: str | None = None) -> None:
        ...

    def get_user_basic(self, user_id: int, request_id: str | None = None) -> BasicUserInfo | None:
        ...


class HttpAuthClient:
    """httpx-backed implementation of AuthClientProtocol with explicit timeouts."""

    def __init__(
        self,
        settings: Settings,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._transport = transport
        self._timeout = httpx.Timeout(
            connect=settings.http_connect_timeout,
            read=settings.http_read_timeout,
            write=settings.http_read_timeout,
            pool=settings.http_connect_timeout,
        )

    def _headers(self, request_id: str | None = None) -> dict[str, str]:
        return {
            "X-Internal-Token": self._settings.internal_service_token,
            "X-Request-ID": request_id or request_id_ctx.get(),
        }

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self._settings.auth_service_url,
            timeout=self._timeout,
            transport=self._transport,
        )

    def validate_session(self, jti: str, request_id: str | None = None) -> SessionValidationResult:
        """Validate session jti remotely against auth-service (sliding 30-min inactivity)."""
        try:
            with self._client() as client:
                response = client.post(
                    "/api/auth/internal/sessions/validate",
                    headers=self._headers(request_id),
                    json={"jti": jti},
                )
        except httpx.HTTPError as exc:
            log_json("ERROR", "auth_session_validate_failed", error=str(exc))
            raise ServiceUnavailableError("Servicio de autenticación no disponible") from exc

        if response.status_code != 200:
            log_json(
                "ERROR",
                "auth_session_validate_unexpected_status",
                status_code=response.status_code,
            )
            raise ServiceUnavailableError("No se pudo verificar la sesión en el servicio de autenticación")

        data = response.json()
        return SessionValidationResult(
            valid=bool(data.get("valid", False)),
            user_id=data.get("user_id"),
            role=data.get("role"),
            full_name=data.get("full_name"),
            email=data.get("email"),
            reason=data.get("reason"),
        )

    def emit_audit_log(self, entry: AuditLogEntry, request_id: str | None = None) -> None:
        """Emit best-effort audit event to auth-service; never fails a committed write."""
        if self._settings.session_validation_mode == "local_jwt_only" and self._transport is None:
            return

        payload = {
            "actor_user_id": entry.actor_user_id,
            "actor_email": entry.actor_email,
            "actor_role": entry.actor_role,
            "service_name": self._settings.service_name,
            "action": entry.action,
            "entity_type": entry.entity_type,
            "entity_id": entry.entity_id,
            "details": entry.details,
            "ip_address": entry.ip_address,
        }
        try:
            with self._client() as client:
                resp = client.post(
                    "/api/auth/internal/audit-logs",
                    headers=self._headers(request_id),
                    json=payload,
                )
                if resp.status_code >= 400:
                    log_json(
                        "WARNING",
                        "audit_log_rejected",
                        status_code=resp.status_code,
                        action=entry.action,
                    )
        except httpx.HTTPError as exc:
            log_json("WARNING", "audit_log_emit_failed", action=entry.action, error=str(exc))

    def get_user_basic(self, user_id: int, request_id: str | None = None) -> BasicUserInfo | None:
        """Optionally retrieve basic user details when admin assigns another organizer_id."""
        if self._settings.session_validation_mode == "local_jwt_only" and self._transport is None:
            return None

        try:
            with self._client() as client:
                resp = client.get(
                    f"/api/auth/internal/users/{user_id}",
                    headers=self._headers(request_id),
                )
            if resp.status_code == 200:
                data = resp.json()
                return BasicUserInfo(
                    id=int(data["id"]),
                    full_name=str(data["full_name"]),
                    email=str(data["email"]),
                    role=str(data["role"]),
                )
        except httpx.HTTPError as exc:
            log_json("WARNING", "auth_user_lookup_failed", user_id=user_id, error=str(exc))
        return None
