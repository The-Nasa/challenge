"""Unit tests for internal endpoints, X-Internal-Token guard, refunds, reports & session revocation."""
from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import (
    INTERNAL_HEADERS,
    FakeAuthClient,
    FakeEventsClient,
    auth_header,
)


def test_internal_endpoints_require_valid_internal_token(client: TestClient) -> None:
    bad_headers = {"X-Internal-Token": "wrong-token"}
    assert client.get("/api/tickets/internal/orders/1").status_code == 403
    assert client.get("/api/tickets/internal/orders/1", headers=bad_headers).status_code == 403
    assert (
        client.post(
            "/api/tickets/internal/orders/1/confirm-payment",
            json={"payment_id": 1, "paid_amount": 100},
            headers=bad_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/tickets/internal/orders/1/refund",
            json={"reason": "test", "refunded_by_user_id": 1},
            headers=bad_headers,
        ).status_code
        == 403
    )
    assert (
        client.get("/api/tickets/internal/attendance-report", headers=bad_headers).status_code
        == 403
    )


def test_internal_refund_respects_finished_event_capacity_rule(
    client: TestClient,
    tokens: dict[str, str],
    fake_events: FakeEventsClient,
) -> None:
    order = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 2},
        headers=auth_header(tokens["buyer_a"]),
    ).json()
    client.post(
        f"/api/tickets/internal/orders/{order['id']}/confirm-payment",
        json={"payment_id": 900, "paid_amount": 240.00},
        headers=INTERNAL_HEADERS,
    )
    assert fake_events.zones[1]["sold_capacity"] == 2

    # Simulate event finished before refund -> tickets invalidated, capacity NOT released
    fake_events.zones[1]["event_status"] = "finalizado"
    refund = client.post(
        f"/api/tickets/internal/orders/{order['id']}/refund",
        json={"reason": "Reembolso post-evento por fallo técnico", "refunded_by_user_id": 1},
        headers=INTERNAL_HEADERS,
    )
    assert refund.status_code == 200
    body = refund.json()
    assert body["status"] == "reembolsada"
    assert body["invalidated_tickets_count"] == 2
    assert body["capacity_released"] is False
    assert body["release_reason"] == "event_finished"

    # Double refund rejected with 409
    again = client.post(
        f"/api/tickets/internal/orders/{order['id']}/refund",
        json={"reason": "Duplicado", "refunded_by_user_id": 1},
        headers=INTERNAL_HEADERS,
    )
    assert again.status_code == 409


def test_internal_attendance_report_filters_rf30(
    client: TestClient,
    tokens: dict[str, str],
) -> None:
    order = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 2, "attendee_name": "Elena Díaz"},
        headers=auth_header(tokens["buyer_a"]),
    ).json()
    paid = client.post(
        f"/api/tickets/internal/orders/{order['id']}/confirm-payment",
        json={"payment_id": 901, "paid_amount": 240.00},
        headers=INTERNAL_HEADERS,
    ).json()
    client.post(
        "/api/tickets/checkin",
        json={"qr_code": paid["tickets"][0]["qr_payload"]},
        headers=auth_header(tokens["validator"]),
    )

    rows_resp = client.get(
        "/api/tickets/internal/attendance-report",
        params={"event_id": 100},
        headers=INTERNAL_HEADERS,
    )
    assert rows_resp.status_code == 200
    rows = rows_resp.json()
    assert len(rows) == 2
    assert sum(1 for r in rows if r["checked_in"]) == 1

    empty_resp = client.get(
        "/api/tickets/internal/attendance-report",
        params={"event_id": 999},
        headers=INTERNAL_HEADERS,
    )
    assert empty_resp.status_code == 200
    assert empty_resp.json() == []


def test_revoked_jwt_session_rejected_with_401_rf02(
    client: TestClient,
    tokens: dict[str, str],
    fake_auth: FakeAuthClient,
) -> None:
    # Active session succeeds
    ok = client.get("/api/tickets/orders/my", headers=auth_header(tokens["buyer_a"]))
    assert ok.status_code == 200

    # After logout/inactivity revocation in auth-service -> 401
    fake_auth.revoked_jtis.add("jti-buyer-a")
    revoked = client.get("/api/tickets/orders/my", headers=auth_header(tokens["buyer_a"]))
    assert revoked.status_code == 401
    assert "expirada" in revoked.json()["detail"].lower()


def test_internal_order_lookup_and_checkout_coupon_sync(
    client: TestClient,
    tokens: dict[str, str],
) -> None:
    order = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 2},
        headers=auth_header(tokens["buyer_a"]),
    ).json()

    lookup = client.get(
        f"/api/tickets/internal/orders/{order['id']}",
        headers=INTERNAL_HEADERS,
    )
    assert lookup.status_code == 200
    assert lookup.json()["id"] == order["id"]
    assert lookup.json()["status"] == "pendiente_pago"

    # Payments service applies coupon MENOS30 (S/ 30.00 off S/ 240.00 -> S/ 210.00) during checkout
    confirmed = client.post(
        f"/api/tickets/internal/orders/{order['id']}/confirm-payment",
        json={
            "payment_id": 999,
            "paid_amount": 210.00,
            "coupon_code": "MENOS30",
            "discount_amount": 30.00,
        },
        headers=INTERNAL_HEADERS,
    )
    assert confirmed.status_code == 200
    data = confirmed.json()
    assert data["status"] == "pagada"
    assert data["coupon_code"] == "MENOS30"
    assert float(data["discount_amount"]) == 30.0
    assert float(data["total_amount"]) == 210.0
    assert len(data["tickets"]) == 2
