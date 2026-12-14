"""Tests for Kubernetes probes, X-Request-ID logging, session revocation, and internal endpoints."""
from __future__ import annotations

from datetime import timedelta

from app.utils.time_utils import now_lima
from tests.conftest import TEST_INTERNAL_TOKEN, auth_header, make_jwt


def test_healthz_and_readyz_root_and_prefixed(test_env):
    client = test_env["client"]

    for path in ("/healthz", "/api/payments/healthz"):
        resp = client.get(path, headers={"X-Request-ID": "req-health-001"})
        assert resp.status_code == 200
        assert resp.headers["X-Request-ID"] == "req-health-001"
        body = resp.json()
        assert body["status"] == "ok"
        assert body["service"] == "payments-analytics-service"
        assert body["timezone"] == "America/Lima"
        assert "/" in body["server_time"]

    for path in ("/readyz", "/api/payments/readyz"):
        resp = client.get(path)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ready"
        assert body["database"] == "connected"


def test_readyz_returns_503_when_database_fails(test_env, monkeypatch):
    client = test_env["client"]

    def _boom():
        raise RuntimeError("db down")

    monkeypatch.setattr("app.routers.health.check_database_connection", _boom)
    resp = client.get("/api/payments/readyz")
    assert resp.status_code == 503
    assert resp.json()["database"] == "disconnected"


def test_internal_endpoints_enforce_x_internal_token(test_env):
    client = test_env["client"]

    # Missing header -> 403
    assert client.get("/api/payments/internal/settings").status_code == 403
    assert (
        client.post(
            "/api/payments/internal/coupons/preview",
            json={"code": "DEMO10", "subtotal": 100.0},
        ).status_code
        == 403
    )

    # Wrong token -> 403
    assert (
        client.get(
            "/api/payments/internal/settings",
            headers={"X-Internal-Token": "wrong-token"},
        ).status_code
        == 403
    )

    # Valid token -> 200
    resp = client.get(
        "/api/payments/internal/settings",
        headers={"X-Internal-Token": TEST_INTERNAL_TOKEN},
    )
    assert resp.status_code == 200
    assert resp.json()["business_name"] == "TicketWave Perú"


def test_remote_session_revocation_returns_401(test_env):
    client = test_env["client"]
    fake_auth = test_env["auth"]

    token, jti = make_jwt(user_id=1, role="admin", email="admin@ticketwave.pe", full_name="Admin")
    # Valid session succeeds
    assert client.get("/api/payments", headers=auth_header(token)).status_code == 200

    # Revoke session (simulates logout or 30-min inactivity expiration in auth-service)
    fake_auth.revoked_jtis.add(jti)
    resp = client.get("/api/payments", headers=auth_header(token))
    assert resp.status_code == 401
    assert "inactividad" in resp.json()["detail"].lower() or "cerrada" in resp.json()["detail"].lower()

    # Expired JWT also returns 401
    expired_token, _ = make_jwt(user_id=1, role="admin", expired=True)
    assert client.get("/api/payments", headers=auth_header(expired_token)).status_code == 401


def test_internal_coupon_preview_does_not_consume_uses(test_env):
    client = test_env["client"]
    admin_token, _ = make_jwt(user_id=1, role="admin")

    now = now_lima()
    create_resp = client.post(
        "/api/payments/coupons",
        headers=auth_header(admin_token),
        json={
            "code": "prev20",
            "discount_type": "percentage",
            "discount_value": 20,
            "valid_from": (now - timedelta(hours=1)).isoformat(),
            "valid_until": (now + timedelta(days=5)).isoformat(),
            "max_uses": 1,
            "is_active": True,
        },
    )
    assert create_resp.status_code == 201

    preview_resp = client.post(
        "/api/payments/internal/coupons/preview",
        headers={"X-Internal-Token": TEST_INTERNAL_TOKEN},
        json={"code": "PREV20", "subtotal": 150.0},
    )
    assert preview_resp.status_code == 200
    data = preview_resp.json()
    assert data["valid"] is True
    assert data["discount_amount"] == 30.0
    assert data["final_amount"] == 120.0

    # Verify current_uses is still 0
    coupons = client.get("/api/payments/coupons", headers=auth_header(admin_token)).json()
    assert coupons[0]["current_uses"] == 0
