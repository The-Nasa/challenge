"""FastAPI dependency providers for inter-service clients (DIP)."""
from __future__ import annotations

from app.clients.http_clients import HttpAuthClient, HttpEventsClient, HttpPaymentsClient
from app.clients.protocols import AuthClientProtocol, EventsClientProtocol, PaymentsClientProtocol


def get_auth_client() -> AuthClientProtocol:
    """Provide the identity & audit client (overridable in tests)."""
    return HttpAuthClient()


def get_events_client() -> EventsClientProtocol:
    """Provide the events catalog & capacity client (overridable in tests)."""
    return HttpEventsClient()


def get_payments_client() -> PaymentsClientProtocol:
    """Provide the coupons & producer branding client (overridable in tests)."""
    return HttpPaymentsClient()
