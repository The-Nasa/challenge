"""Unit tests for RF-08 (cross-service audit logs) and /api/auth/internal/* endpoints."""
from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient

from app.security import decode_access_token
from app.utils.time_utils import lima_now
from tests.conftest import register_buyer


def test_internal_endpoints_reject_missing_or_invalid_token(client: TestClient) -> None:
    bad_headers = {"X-Internal-Token": "wrong-token"}

    for headers in ({}, bad_headers):
        assert client.post(
            "/api/auth/internal/sessions/validate",
            json={"jti": "any-jti"},
            headers=headers,
        ).status_code == 403
        assert client.post(
            "/api/auth/internal/audit-logs",
            json={"service_name": "events-service", "action": "EVENT_CREATED", "entity_type": "event"},
            headers=headers,
        ).status_code == 403
        assert client.get("/api/auth/internal/users/1", headers=headers).status_code == 403


def test_internal_session_validate_and_sliding_window(
    client: TestClient,
    internal_headers: dict[str, str],
) -> None:
    buyer = register_buyer(client, dni="79111111", phone="991111111", email="sessionok@example.com")
    jti = decode_access_token(buyer["access_token"])["jti"]

    ok_res = client.post(
        "/api/auth/internal/sessions/validate",
        json={"jti": jti},
        headers=internal_headers,
    )
    assert ok_res.status_code == 200
    body = ok_res.json()
    assert body["valid"] is True
    assert body["user_id"] == buyer["user"]["id"]
    assert body["role"] == "comprador"
    assert body["email"] == "sessionok@example.com"
    assert body["full_name"] == "María López"
    assert body["reason"] is None

    not_found = client.post(
        "/api/auth/internal/sessions/validate",
        json={"jti": "unknown-jti"},
        headers=internal_headers,
    )
    assert not_found.status_code == 200
    assert not_found.json()["valid"] is False
    assert not_found.json()["reason"] == "session_not_found"


def test_internal_get_user(
    client: TestClient,
    internal_headers: dict[str, str],
) -> None:
    buyer = register_buyer(client, dni="79222222", phone="992222222", email="internalu@example.com")
    user_id = buyer["user"]["id"]

    res = client.get(f"/api/auth/internal/users/{user_id}", headers=internal_headers)
    assert res.status_code == 200
    assert res.json()["email"] == "internalu@example.com"
    assert "password_hash" not in res.json()

    assert client.get("/api/auth/internal/users/999999", headers=internal_headers).status_code == 404


def test_internal_audit_ingest_and_admin_query_filters_rf08(
    client: TestClient,
    admin_headers: dict[str, str],
    internal_headers: dict[str, str],
) -> None:
    ingest1 = client.post(
        "/api/auth/internal/audit-logs",
        json={
            "actor_user_id": 1,
            "actor_email": "admin@ticketwave.pe",
            "actor_role": "admin",
            "service_name": "payments-analytics-service",
            "action": "PAYMENT_REFUNDED",
            "entity_type": "payment",
            "entity_id": "42",
            "details": '{"reason": "Solicitud del comprador"}',
            "ip_address": "127.0.0.1",
        },
        headers=internal_headers,
    )
    assert ingest1.status_code == 201
    assert ingest1.json()["action"] == "PAYMENT_REFUNDED"

    ingest2 = client.post(
        "/api/auth/internal/audit-logs",
        json={
            "actor_user_id": 2,
            "actor_email": "org@ticketwave.pe",
            "actor_role": "organizador",
            "service_name": "events-service",
            "action": "EVENT_CREATED",
            "entity_type": "event",
            "entity_id": "7",
        },
        headers=internal_headers,
    )
    assert ingest2.status_code == 201

    # Query filtered by service_name & action
    filtered = client.get(
        "/api/auth/audit-logs?service_name=payments-analytics-service&action=PAYMENT_REFUNDED",
        headers=admin_headers,
    )
    assert filtered.status_code == 200
    rows = filtered.json()
    assert len(rows) == 1
    assert rows[0]["entity_id"] == "42"
    assert rows[0]["entity_type"] == "payment"

    # Query filtered by entity_type & actor_user_id
    by_actor = client.get(
        "/api/auth/audit-logs?entity_type=event&actor_user_id=2",
        headers=admin_headers,
    )
    assert by_actor.status_code == 200
    assert len(by_actor.json()) == 1
    assert by_actor.json()[0]["action"] == "EVENT_CREATED"

    # Date range filter (America/Lima today)
    today_lima = lima_now().date()
    by_date = client.get(
        f"/api/auth/audit-logs?date_from={today_lima.isoformat()}&date_to={today_lima.isoformat()}",
        headers=admin_headers,
    )
    assert by_date.status_code == 200
    assert len(by_date.json()) >= 2

    # Out-of-range future date returns empty
    tomorrow_lima = today_lima + timedelta(days=2)
    future_res = client.get(
        f"/api/auth/audit-logs?date_from={tomorrow_lima.isoformat()}",
        headers=admin_headers,
    )
    assert future_res.status_code == 200
    assert future_res.json() == []

    # Pagination limit/offset
    paged = client.get("/api/auth/audit-logs?limit=1&offset=0", headers=admin_headers)
    assert paged.status_code == 200
    assert len(paged.json()) == 1
