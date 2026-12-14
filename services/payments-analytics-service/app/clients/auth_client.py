"""HTTP client for identity session validation and audit log ingestion."""
from __future__ import annotations

from typing import Any, Optional

import httpx

from app.config import HTTP_CONNECT_TIMEOUT_SECONDS, HTTP_READ_TIMEOUT_SECONDS, settings
from app.exceptions import UnauthorizedError
from app.logging_utils import get_request_id, log_json


class AuthClient:
    """Thin httpx gateway communicating over internal REST with X-Internal-Token."""

    def __init__(self, base_url: str | None = None, internal_token: str | None = None) -> None:
        self.base_url = (base_url or settings.auth_service_url).rstrip("/")
        self.internal_token = internal_token or settings.internal_service_token
        self.timeout = httpx.Timeout(
            connect=HTTP_CONNECT_TIMEOUT_SECONDS,
            read=HTTP_READ_TIMEOUT_SECONDS,
            write=HTTP_READ_TIMEOUT_SECONDS,
            pool=HTTP_CONNECT_TIMEOUT_SECONDS,
        )

    def _headers(self) -> dict[str, str]:
        return {
            "X-Internal-Token": self.internal_token,
            "X-Request-ID": get_request_id(),
        }

    def validate_session(self, jti: str) -> dict[str, Any]:
        url = f"{self.base_url}/api/auth/internal/sessions/validate"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, json={"jti": jti}, headers=self._headers())
        except httpx.HTTPError as exc:
            log_json("ERROR", "session_validation_transport_error", error=str(exc))
            raise UnauthorizedError("No se pudo validar la sesión activa") from exc

        if response.status_code != 200:
            log_json("WARNING", "session_validation_rejected", status_code=response.status_code)
            raise UnauthorizedError("Sesión expirada por inactividad o cerrada")
        return response.json()

    def post_audit_log(
        self,
        *,
        actor_user_id: Optional[int],
        actor_email: Optional[str],
        actor_role: Optional[str],
        action: str,
        entity_type: str,
        entity_id: Optional[str],
        details: Optional[str] = None,
    ) -> None:
        url = f"{self.base_url}/api/auth/internal/audit-logs"
        payload = {
            "actor_user_id": actor_user_id,
            "actor_email": actor_email,
            "actor_role": actor_role,
            "service_name": settings.service_name,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "details": details,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, json=payload, headers=self._headers())
                if response.status_code >= 400:
                    log_json(
                        "WARNING",
                        "audit_log_delivery_failed",
                        action=action,
                        status_code=response.status_code,
                    )
        except httpx.HTTPError as exc:
            log_json("WARNING", "audit_log_transport_error", action=action, error=str(exc))
