"""Typed domain exceptions mapped deterministically to HTTP status codes."""
from __future__ import annotations


class DomainError(Exception):
    """Base domain exception with explicit HTTP status code."""

    def __init__(self, detail: str, status_code: int = 400) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


class BadRequestError(DomainError):
    def __init__(self, detail: str) -> None:
        super().__init__(detail=detail, status_code=400)


class UnauthorizedError(DomainError):
    def __init__(self, detail: str = "No autenticado") -> None:
        super().__init__(detail=detail, status_code=401)


class ForbiddenError(DomainError):
    def __init__(self, detail: str = "No tiene permisos para realizar esta acción") -> None:
        super().__init__(detail=detail, status_code=403)


class NotFoundError(DomainError):
    def __init__(self, detail: str) -> None:
        super().__init__(detail=detail, status_code=404)


class ConflictError(DomainError):
    def __init__(self, detail: str) -> None:
        super().__init__(detail=detail, status_code=409)


class UpstreamServiceError(DomainError):
    def __init__(self, detail: str, status_code: int = 502) -> None:
        super().__init__(detail=detail, status_code=status_code)
