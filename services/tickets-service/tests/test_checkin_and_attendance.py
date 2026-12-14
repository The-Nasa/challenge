"""Unit tests for door QR check-in and live event attendance panel (RF-21, RF-22, BR-02, BR-03)."""
from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import CheckInLog, Ticket
from tests.conftest import INTERNAL_HEADERS, FakeAuthClient, auth_header


def _issue_tickets(client: TestClient, tokens: dict[str, str], zone_id: int = 1, qty: int = 2) -> dict:
    order = client.post(
        "/api/tickets/orders",
        json={"event_id": 100, "zone_id": zone_id, "quantity": qty, "attendee_name": "Carlos Ruiz"},
        headers=auth_header(tokens["buyer_a"]),
    ).json()
    return client.post(
        f"/api/tickets/internal/orders/{order['id']}/confirm-payment",
        json={"payment_id": 700 + order["id"], "paid_amount": float(order["total_amount"])},
        headers=INTERNAL_HEADERS,
    ).json()


def test_checkin_valid_then_duplicate_rejected_br02(
    client: TestClient,
    db_session: Session,
    tokens: dict[str, str],
    fake_auth: FakeAuthClient,
) -> None:
    paid = _issue_tickets(client, tokens, qty=2)
    qr_code = paid["tickets"][0]["qr_payload"]

    # First check-in -> 200 VALIDO
    first = client.post(
        "/api/tickets/checkin",
        json={"qr_code": qr_code.lower(), "event_id": 100},
        headers=auth_header(tokens["validator"]),
    )
    assert first.status_code == 200
    f_body = first.json()
    assert f_body["valid"] is True
    assert f_body["decision"] == "VALIDO"
    assert f_body["reason_code"] == "INGRESO_REGISTRADO"
    assert f_body["ticket"]["status"] == "usado"
    assert f_body["checked_in_by_name"] == "Validador Puerta 1"
    assert any(log["action"] == "TICKET_CHECKIN" for log in fake_auth.audit_logs)

    # Second check-in -> 409 YA_USADO with top-level JSON & first_checked_in_at
    second = client.post(
        "/api/tickets/checkin",
        json={"qr_code": qr_code, "event_id": 100},
        headers=auth_header(tokens["validator"]),
    )
    assert second.status_code == 409
    s_body = second.json()
    assert s_body["valid"] is False
    assert s_body["decision"] == "RECHAZADO"
    assert s_body["reason_code"] == "YA_USADO"
    assert s_body["first_checked_in_at"] is not None
    assert s_body["checked_in_by_name"] == "Validador Puerta 1"
    assert "ya usado" in s_body["message"].lower()

    logs = db_session.query(CheckInLog).all()
    assert len(logs) == 2


def test_checkin_rejects_invalid_other_event_refunded_and_cancelled_br03(
    client: TestClient,
    db_session: Session,
    tokens: dict[str, str],
) -> None:
    # 1. Invalid / unknown QR -> 404 INVALIDO
    invalid = client.post(
        "/api/tickets/checkin",
        json={"qr_code": "TW-NONEXIST-0000"},
        headers=auth_header(tokens["validator"]),
    )
    assert invalid.status_code == 404
    assert invalid.json()["reason_code"] == "INVALIDO"
    assert invalid.json()["valid"] is False

    # 2. Wrong event_id -> 409 OTRO_EVENTO
    paid = _issue_tickets(client, tokens, qty=2)
    t1_qr = paid["tickets"][0]["qr_payload"]
    t2_id = paid["tickets"][1]["id"]
    t2_qr = paid["tickets"][1]["qr_payload"]

    wrong_event = client.post(
        "/api/tickets/checkin",
        json={"qr_code": t1_qr, "event_id": 999},
        headers=auth_header(tokens["admin"]),
    )
    assert wrong_event.status_code == 409
    assert wrong_event.json()["reason_code"] == "OTRO_EVENTO"

    # 3. Cancelled ticket -> 409 CANCELADO
    t2_row = db_session.get(Ticket, t2_id)
    assert t2_row is not None
    t2_row.status = "cancelado"
    db_session.commit()
    cancelled = client.post(
        "/api/tickets/checkin",
        json={"qr_code": t2_qr},
        headers=auth_header(tokens["validator"]),
    )
    assert cancelled.status_code == 409
    assert cancelled.json()["reason_code"] == "CANCELADO"

    # 4. Refunded order invalidates tickets -> 409 REEMBOLSADO
    refund_resp = client.post(
        f"/api/tickets/internal/orders/{paid['id']}/refund",
        json={"reason": "Solicitud del comprador", "refunded_by_user_id": 1},
        headers=INTERNAL_HEADERS,
    )
    assert refund_resp.status_code == 200

    refunded = client.post(
        "/api/tickets/checkin",
        json={"qr_code": t1_qr},
        headers=auth_header(tokens["validator"]),
    )
    assert refunded.status_code == 409
    assert refunded.json()["reason_code"] == "REEMBOLSADO"
    assert refunded.json()["decision"] == "RECHAZADO"


def test_checkin_rbac_enforced_br07(client: TestClient, tokens: dict[str, str]) -> None:
    for forbidden_role in ("buyer_a", "organizer"):
        resp = client.post(
            "/api/tickets/checkin",
            json={"qr_code": "TW-12345678-ABCD"},
            headers=auth_header(tokens[forbidden_role]),
        )
        assert resp.status_code == 403


def test_live_attendance_panel_and_rbac_rf22(
    client: TestClient,
    tokens: dict[str, str],
) -> None:
    vip_order = _issue_tickets(client, tokens, zone_id=1, qty=2)
    gen_order = _issue_tickets(client, tokens, zone_id=2, qty=2)
    refunded_order = _issue_tickets(client, tokens, zone_id=2, qty=1)

    # Refund the 1-ticket order -> must be EXCLUDED from attendance metrics
    client.post(
        f"/api/tickets/internal/orders/{refunded_order['id']}/refund",
        json={"reason": "Anulado", "refunded_by_user_id": 1},
        headers=INTERNAL_HEADERS,
    )

    # Check-in 1 VIP ticket
    client.post(
        "/api/tickets/checkin",
        json={"qr_code": vip_order["tickets"][0]["qr_payload"]},
        headers=auth_header(tokens["validator"]),
    )

    panel = client.get(
        "/api/tickets/events/100/attendance",
        headers=auth_header(tokens["validator"]),
    )
    assert panel.status_code == 200
    data = panel.json()
    assert data["sold_tickets"] == 4
    assert data["checked_in_tickets"] == 1
    assert data["pending_checkin_tickets"] == 3
    assert data["attendance_pct"] == 25.0
    assert len(data["by_zone"]) == 2
    assert len(data["recent_checkins"]) == 1
    assert data["recent_checkins"][0]["ticket_code"] == vip_order["tickets"][0]["ticket_code"]

    # Organizer owner allowed, foreign organizer & buyer blocked (403)
    assert (
        client.get(
            "/api/tickets/events/100/attendance", headers=auth_header(tokens["organizer"])
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/api/tickets/events/100/attendance", headers=auth_header(tokens["other_organizer"])
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/tickets/events/100/attendance", headers=auth_header(tokens["buyer_a"])
        ).status_code
        == 403
    )
