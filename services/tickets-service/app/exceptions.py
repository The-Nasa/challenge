"""Typed domain exceptions mapped to deterministic HTTP status codes."""
from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """Base domain exception with explicit HTTP status code and Spanish message."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        error_code: str = "DOMAIN_ERROR",
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.extra = extra or {}


class BadRequestError(DomainError):
    """Raised when input or domain invariants fail validation (HTTP 400)."""

    def __init__(self, message: str, error_code: str = "BAD_REQUEST") -> None:
        super().__init__(message=message, status_code=400, error_code=error_code)


class UnauthorizedError(DomainError):
    """Raised when authentication or session validation fails (HTTP 401)."""

    def __init__(self, message: str = "No autenticado o sesión expirada") -> None:
        super().__init__(message=message, status_code=401, error_code="UNAUTHORIZED")


class ForbiddenError(DomainError):
    """Raised when RBAC or resource ownership forbids access (HTTP 403)."""

    def __init__(self, message: str = "No tiene permisos para realizar esta acción") -> None:
        super().__init__(message=message, status_code=403, error_code="FORBIDDEN")


class NotFoundError(DomainError):
    """Raised when a domain entity does not exist (HTTP 404)."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=404, error_code="NOT_FOUND")


class ConflictError(DomainError):
    """Raised on capacity, state transition, or duplicate conflicts (HTTP 409)."""

    def __init__(self, message: str, error_code: str = "CONFLICT") -> None:
        super().__init__(message=message, status_code=409, error_code=error_code)


class UpstreamServiceError(DomainError):
    """Raised when a required sibling microservice is unavailable (HTTP 502/503)."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message=message, status_code=status_code, error_code="UPSTREAM_ERROR")
