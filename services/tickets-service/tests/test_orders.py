"""Unit tests for order creation, 15-min reservation, expiration, cancel, coupons & RBAC (RF-15..RF-17)."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Order
from app.utils.time_utils import now_lima, parse_iso_to_lima
from tests.conftest import FakeAuthClient, FakeEventsClient, auth_header


def test_create_order_reserves_capacity_and_sets_15_min_ttl(
    client: TestClient,
    tokens: dict[str, str],
    fake_events: FakeEventsClient,
    fake_auth: FakeAuthClient,
) -> None:
    resp = client.post(
        "/api/tickets/orders",
        json={
            "event_id": 100,
            "zone_id": 1,
            "quantity": 2,
            "attendee_name": "Ana Quispe",
            "attendee_dni": "72345678",
        },
        headers=auth_header(tokens["buyer_a"]),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["order_code"].startswith("ORD-")
    assert data["status"] == "pendiente_pago"
    assert Decimal(str(data["unit_price"])) == Decimal("120.00")
    assert Decimal(str(data["subtotal_amount"])) == Decimal("240.00")
    assert Decimal(str(data["discount_amount"])) == Decimal("0.00")
    assert Decimal(str(data["total_amount"])) == Decimal("240.00")
    assert data["event_title"] == "Rock en Lima 2026"
    assert data["zone_name"] == "VIP"

    # Verify ~15 minute TTL
    created_dt = parse_iso_to_lima(data["created_at"])
    expires_dt = parse_iso_to_lima(data["expires_at"])
    ttl_minutes = (expires_dt - created_dt).total_seconds() / 60.0
    assert 14.5 <= ttl_minutes <= 15.5
    assert fake_events.zones[1]["reserved_capacity"] == 2
    assert any(log["action"] == "ORDER_CREATED" for log in fake_auth.audit_logs)


def test_create_order_with_coupon_and_invalid_coupon(
    client: TestClient,
    tokens: dict[str, str],
) -> None:
    ok_resp = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 2, "coupon_code": "desc20"},
        headers=auth_header(tokens["buyer_a"]),
    )
    assert ok_resp.status_code == 201
    order = ok_resp.json()
    assert order["coupon_code"] == "DESC20"
    assert Decimal(str(order["subtotal_amount"])) == Decimal("240.00")
    assert Decimal(str(order["discount_amount"])) == Decimal("48.00")
    assert Decimal(str(order["total_amount"])) == Decimal("192.00")

    bad_resp = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 1, "coupon_code": "NOEXISTE"},
        headers=auth_header(tokens["buyer_b"]),
    )
    assert bad_resp.status_code == 400


def test_oversell_rejected_with_409_br01(
    client: TestClient,
    tokens: dict[str, str],
    fake_events: FakeEventsClient,
) -> None:
    # Restrict zone 1 to 2 seats and make zone 2 full so event transitions to agotado
    fake_events.zones[1]["total_capacity"] = 2
    fake_events.zones[2]["sold_capacity"] = 10

    r1 = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 2},
        headers=auth_header(tokens["buyer_a"]),
    )
    assert r1.status_code == 201
    assert fake_events.zones[1]["event_status"] == "agotado"

    r2 = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 1},
        headers=auth_header(tokens["buyer_b"]),
    )
    assert r2.status_code == 409


def test_max_per_order_and_event_mismatch_validation(
    client: TestClient,
    tokens: dict[str, str],
) -> None:
    too_many = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 4},  # max_per_order is 3
        headers=auth_header(tokens["buyer_a"]),
    )
    assert too_many.status_code == 400

    wrong_event = client.post(
        "/api/tickets/orders",
        json={"event_id": 999, "zone_id": 1, "quantity": 1},
        headers=auth_header(tokens["buyer_a"]),
    )
    assert wrong_event.status_code == 400


def test_cancel_order_releases_capacity_br04(
    client: TestClient,
    tokens: dict[str, str],
    fake_events: FakeEventsClient,
) -> None:
    fake_events.zones[1]["total_capacity"] = 2
    fake_events.zones[2]["sold_capacity"] = 10

    created = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 2},
        headers=auth_header(tokens["buyer_a"]),
    ).json()
    assert fake_events.zones[1]["event_status"] == "agotado"

    # Buyer B cannot cancel Buyer A's order
    forbidden = client.post(
        f"/api/tickets/orders/{created['id']}/cancel",
        headers=auth_header(tokens["buyer_b"]),
    )
    assert forbidden.status_code == 403

    # Buyer A cancels -> seats released & event back to publicado
    cancelled = client.post(
        f"/api/tickets/orders/{created['id']}/cancel",
        headers=auth_header(tokens["buyer_a"]),
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelada"
    assert fake_events.zones[1]["reserved_capacity"] == 0
    assert fake_events.zones[1]["event_status"] == "publicado"

    # Cancelling again yields 409
    again = client.post(
        f"/api/tickets/orders/{created['id']}/cancel",
        headers=auth_header(tokens["buyer_a"]),
    )
    assert again.status_code == 409


def test_expire_stale_orders_releases_capacity_idempotently_br04(
    client: TestClient,
    db_session: Session,
    tokens: dict[str, str],
    fake_events: FakeEventsClient,
) -> None:
    created = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 2},
        headers=auth_header(tokens["buyer_a"]),
    ).json()
    assert fake_events.zones[1]["reserved_capacity"] == 2

    # Force expires_at into the past (>15 min elapsed)
    order_row = db_session.get(Order, created["id"])
    assert order_row is not None
    order_row.expires_at = now_lima() - timedelta(minutes=1)
    db_session.commit()

    exp_resp = client.post(
        "/api/tickets/orders/expire-stale",
        headers=auth_header(tokens["admin"]),
    )
    assert exp_resp.status_code == 200
    body = exp_resp.json()
    assert body["expired_orders_count"] == 1
    assert body["released_seats_count"] == 2
    assert created["id"] in body["expired_order_ids"]
    assert fake_events.zones[1]["reserved_capacity"] == 0

    # Calling expire-stale again is completely idempotent
    exp_again = client.post(
        "/api/tickets/orders/expire-stale",
        headers=auth_header(tokens["admin"]),
    )
    assert exp_again.status_code == 200
    assert exp_again.json()["expired_orders_count"] == 0


def test_immutable_order_price_snapshot_br06(
    client: TestClient,
    tokens: dict[str, str],
    fake_events: FakeEventsClient,
) -> None:
    created = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 2},
        headers=auth_header(tokens["buyer_a"]),
    ).json()

    # Later organizer changes zone price in events-service from 120 to 250
    fake_events.zones[1]["unit_price"] = Decimal("250.00")

    detail = client.get(
        f"/api/tickets/orders/{created['id']}",
        headers=auth_header(tokens["buyer_a"]),
    )
    assert detail.status_code == 200
    assert Decimal(str(detail.json()["unit_price"])) == Decimal("120.00")
    assert Decimal(str(detail.json()["total_amount"])) == Decimal("240.00")


def test_order_rbac_and_buyer_isolation_br07(
    client: TestClient,
    tokens: dict[str, str],
) -> None:
    # Validador cannot create orders
    val_resp = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 1},
        headers=auth_header(tokens["validator"]),
    )
    assert val_resp.status_code == 403

    order_a = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 1},
        headers=auth_header(tokens["buyer_a"]),
    ).json()

    # Buyer B cannot read Buyer A's order
    assert (
        client.get(
            f"/api/tickets/orders/{order_a['id']}",
            headers=auth_header(tokens["buyer_b"]),
        ).status_code
        == 403
    )

    # Other organizer cannot read organizer 20's event order
    assert (
        client.get(
            f"/api/tickets/orders/{order_a['id']}",
            headers=auth_header(tokens["other_organizer"]),
        ).status_code
        == 403
    )

    # Event organizer & admin CAN read it and list orders
    assert (
        client.get(
            f"/api/tickets/orders/{order_a['id']}",
            headers=auth_header(tokens["organizer"]),
        ).status_code
        == 200
    )
    org_list = client.get("/api/tickets/orders", headers=auth_header(tokens["organizer"]))
    assert org_list.status_code == 200
    assert len(org_list.json()) == 1

    other_org_list = client.get(
        "/api/tickets/orders", headers=auth_header(tokens["other_organizer"])
    )
    assert other_org_list.status_code == 200
    assert len(other_org_list.json()) == 0

    buyer_list = client.get("/api/tickets/orders", headers=auth_header(tokens["buyer_a"]))
    assert buyer_list.status_code == 403


def test_order_creation_compensates_release_on_db_error(
    client: TestClient,
    db_session: Session,
    tokens: dict[str, str],
    fake_events: FakeEventsClient,
    monkeypatch,
) -> None:
    def _boom():
        raise RuntimeError("simulated DB failure")

    monkeypatch.setattr(db_session, "commit", _boom)

    try:
        client.post(
            "/api/tickets/orders",
            json={"event_id": 100, "zone_id": 1, "quantity": 2},
            headers=auth_header(tokens["buyer_a"]),
        )
    except RuntimeError:
        pass

    # Reservation was compensated immediately
    assert fake_events.zones[1]["reserved_capacity"] == 0
    assert any(
        action == "release" and params["source"] == "reservation_cancelled"
        for action, params in fake_events.calls
    )
