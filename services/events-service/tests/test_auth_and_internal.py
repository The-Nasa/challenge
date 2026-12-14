"""Tests for JWT validation, remote vs local session modes, internal token guard, and HttpAuthClient."""
from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.clients.auth_client import AuditLogEntry, HttpAuthClient
from app.config import Settings, get_settings
from app.exceptions import ServiceUnavailableError
from app.main import app
from tests.conftest import (
    FakeAuthClient,
    TEST_INTERNAL_TOKEN,
    auth_headers,
    make_jwt,
)


def test_auth_errors_and_revoked_remote_session(
    client: TestClient,
    fake_auth_client: FakeAuthClient,
) -> None:
    # Missing Authorization header
    assert client.get("/api/events").status_code == 401

    # Expired token
    expired = make_jwt(
        user_id=1,
        role="admin",
        email="admin@ticketwave.pe",
        full_name="Admin",
        expires_delta=timedelta(minutes=-5),
    )
    assert client.get("/api/events", headers=auth_headers(expired)).status_code == 401

    # Wrong signature
    bad_sig = make_jwt(
        user_id=1,
        role="admin",
        email="admin@ticketwave.pe",
        full_name="Admin",
        secret="test-secret-wrong-signature-key-9999",
    )
    assert client.get("/api/events", headers=auth_headers(bad_sig)).status_code == 401

    # Revoked/inactive jti rejected in remote mode
    revoked_jti = "revoked-session-jti-001"
    fake_auth_client.revoked_jtis.add(revoked_jti)
    revoked_token = make_jwt(
        user_id=1,
        role="admin",
        email="admin@ticketwave.pe",
        full_name="Admin",
        jti=revoked_jti,
    )
    resp = client.get("/api/events", headers=auth_headers(revoked_token))
    assert resp.status_code == 401
    assert "Sesión expirada" in resp.json()["detail"]


def test_local_jwt_only_mode_skips_remote_validation(
    client: TestClient,
    test_settings: Settings,
    fake_auth_client: FakeAuthClient,
) -> None:
    local_settings = replace(test_settings, session_validation_mode="local_jwt_only")
    app.dependency_overrides[get_settings] = lambda: local_settings
    try:
        jti = "local-only-jti-001"
        fake_auth_client.revoked_jtis.add(jti)
        token = make_jwt(
            user_id=1,
            role="admin",
            email="admin@ticketwave.pe",
            full_name="Admin",
            jti=jti,
        )
        resp = client.get("/api/events", headers=auth_headers(token))
        assert resp.status_code == 200
        assert jti not in fake_auth_client.validate_calls
    finally:
        app.dependency_overrides[get_settings] = lambda: test_settings


def test_internal_endpoints_require_valid_x_internal_token(client: TestClient) -> None:
    assert client.get("/api/events/internal/summary").status_code == 403
    assert client.get(
        "/api/events/internal/summary",
        headers={"X-Internal-Token": "wrong-token"},
    ).status_code == 403
    assert client.get(
        "/api/events/internal/summary",
        headers={"X-Internal-Token": TEST_INTERNAL_TOKEN},
    ).status_code == 200


def test_http_auth_client_with_mock_transport(test_settings: Settings) -> None:
    recorded_headers: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        recorded_headers.append(dict(request.headers))
        if request.url.path == "/api/auth/internal/sessions/validate":
            return httpx.Response(
                200,
                json={
                    "valid": True,
                    "user_id": 2,
                    "role": "organizador",
                    "full_name": "Org Remoto",
                    "email": "org@ticketwave.pe",
                },
            )
        if request.url.path == "/api/auth/internal/audit-logs":
            return httpx.Response(201, json={"id": 1})
        if request.url.path == "/api/auth/internal/users/7":
            return httpx.Response(
                200,
                json={"id": 7, "full_name": "Org Siete", "email": "org7@ticketwave.pe", "role": "organizador"},
            )
        return httpx.Response(404)

    http_client = HttpAuthClient(test_settings, transport=httpx.MockTransport(handler))
    res = http_client.validate_session("jti-abc", request_id="req-99")
    assert res.valid is True
    assert res.full_name == "Org Remoto"
    assert recorded_headers[0]["x-internal-token"] == TEST_INTERNAL_TOKEN
    assert recorded_headers[0]["x-request-id"] == "req-99"

    http_client.emit_audit_log(
        AuditLogEntry(action="EVENT_CREATED", entity_type="event", entity_id="1"),
        request_id="req-99",
    )
    user = http_client.get_user_basic(7, request_id="req-99")
    assert user is not None and user.full_name == "Org Siete"

    # Unreachable auth-service raises ServiceUnavailableError on validate_session, but audit is best-effort
    def fail_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    broken_client = HttpAuthClient(test_settings, transport=httpx.MockTransport(fail_handler))
    with pytest.raises(ServiceUnavailableError):
        broken_client.validate_session("jti-down")
    # emit_audit_log must NOT raise
    broken_client.emit_audit_log(AuditLogEntry(action="EVENT_CREATED", entity_type="event", entity_id="1"))
