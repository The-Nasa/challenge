"""Unit tests for ticket emission, buyer portal, QR PNG & PDF generation (RF-18..RF-20)."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Order
from app.utils.time_utils import now_lima
from tests.conftest import (
    INTERNAL_HEADERS,
    FakeEventsClient,
    FakePaymentsClient,
    auth_header,
)


def _create_and_pay_order(client: TestClient, tokens: dict[str, str], quantity: int = 2) -> dict:
    order = client.post(
        "/api/tickets/orders",
        json={
            "event_id": 100,
            "zone_id": 1,
            "quantity": quantity,
            "attendee_name": "Ana Quispe",
            "attendee_dni": "72345678",
        },
        headers=auth_header(tokens["buyer_a"]),
    ).json()

    confirmed = client.post(
        f"/api/tickets/internal/orders/{order['id']}/confirm-payment",
        json={"payment_id": 501, "paid_amount": float(order["total_amount"])},
        headers=INTERNAL_HEADERS,
    )
    assert confirmed.status_code == 200
    return confirmed.json()


def test_confirm_payment_emits_unique_qr_tickets_and_confirms_sale(
    client: TestClient,
    tokens: dict[str, str],
    fake_events: FakeEventsClient,
) -> None:
    paid = _create_and_pay_order(client, tokens, quantity=2)
    assert paid["status"] == "pagada"
    assert paid["payment_id"] == 501
    assert paid["paid_at"] is not None
    assert len(paid["tickets"]) == 2

    codes = {t["ticket_code"] for t in paid["tickets"]}
    assert len(codes) == 2
    for t in paid["tickets"]:
        assert t["ticket_code"].startswith("TW-")
        assert t["qr_payload"] == t["ticket_code"]
        assert t["status"] == "emitido"
        assert Decimal(str(t["unit_price"])) == Decimal("120.00")

    assert fake_events.zones[1]["reserved_capacity"] == 0
    assert fake_events.zones[1]["sold_capacity"] == 2


def test_confirm_payment_rejects_expired_order_and_wrong_amount(
    client: TestClient,
    db_session: Session,
    tokens: dict[str, str],
    fake_events: FakeEventsClient,
) -> None:
    # 1. Wrong amount -> 400
    order1 = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": 1, "quantity": 1},
        headers=auth_header(tokens["buyer_a"]),
    ).json()
    wrong_amt = client.post(
        f"/api/tickets/internal/orders/{order1['id']}/confirm-payment",
        json={"payment_id": 502, "paid_amount": 10.00},
        headers=INTERNAL_HEADERS,
    )
    assert wrong_amt.status_code == 400

    # 2. Expired order -> 409 & capacity released
    row = db_session.get(Order, order1["id"])
    assert row is not None
    row.expires_at = now_lima() - timedelta(minutes=5)
    db_session.commit()

    expired = client.post(
        f"/api/tickets/internal/orders/{order1['id']}/confirm-payment",
        json={"payment_id": 503, "paid_amount": 120.00},
        headers=INTERNAL_HEADERS,
    )
    assert expired.status_code == 409
    assert fake_events.zones[1]["reserved_capacity"] == 0


def test_my_portal_qr_png_pdf_and_buyer_isolation(
    client: TestClient,
    tokens: dict[str, str],
    fake_payments: FakePaymentsClient,
) -> None:
    paid = _create_and_pay_order(client, tokens, quantity=2)
    ticket_id = paid["tickets"][0]["id"]

    # Buyer A sees own orders and tickets
    my_orders = client.get("/api/tickets/orders/my", headers=auth_header(tokens["buyer_a"]))
    assert my_orders.status_code == 200
    assert len(my_orders.json()) == 1
    assert len(my_orders.json()[0]["tickets"]) == 2

    my_tickets = client.get("/api/tickets/my", headers=auth_header(tokens["buyer_a"]))
    assert my_tickets.status_code == 200
    assert len(my_tickets.json()) == 2

    # Ticket detail
    detail = client.get(f"/api/tickets/{ticket_id}", headers=auth_header(tokens["buyer_a"]))
    assert detail.status_code == 200
    assert detail.json()["id"] == ticket_id

    # QR PNG magic bytes
    qr_resp = client.get(f"/api/tickets/{ticket_id}/qr", headers=auth_header(tokens["buyer_a"]))
    assert qr_resp.status_code == 200
    assert qr_resp.headers["content-type"] == "image/png"
    assert qr_resp.content.startswith(b"\x89PNG\r\n\x1a\n")

    # PDF %PDF- header
    pdf_resp = client.get(f"/api/tickets/{ticket_id}/pdf", headers=auth_header(tokens["buyer_a"]))
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
    assert len(pdf_resp.content) > 1000

    # Safe branding fallback still yields valid PDF
    fake_payments.fail_branding = True
    pdf_fallback = client.get(
        f"/api/tickets/{ticket_id}/pdf", headers=auth_header(tokens["buyer_a"])
    )
    assert pdf_fallback.status_code == 200
    assert pdf_fallback.content.startswith(b"%PDF-")

    # Buyer B is strictly blocked (403) from detail, QR, and PDF
    for suffix in ("", "/qr", "/pdf"):
        blocked = client.get(
            f"/api/tickets/{ticket_id}{suffix}",
            headers=auth_header(tokens["buyer_b"]),
        )
        assert blocked.status_code == 403
