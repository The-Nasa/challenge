"""Tests for RF-26 & BR-05 (Refunds, mandatory reason, admin-only RBAC, financial exclusion)."""
from __future__ import annotations

from tests.conftest import auth_header, make_jwt


def test_refund_rbac_mandatory_reason_and_financial_exclusion_br05(test_env):
    client = test_env["client"]
    tickets_gw = test_env["tickets"]
    auth_gw = test_env["auth"]

    admin_token, _ = make_jwt(user_id=1, role="admin", email="admin@ticketwave.pe", full_name="Admin Root")
    org_token, _ = make_jwt(user_id=2, role="organizador", email="org@ticketwave.pe", full_name="Org Lima")
    val_token, _ = make_jwt(user_id=3, role="validador", email="val@ticketwave.pe", full_name="Val Puerta")
    buyer_token, _ = make_jwt(user_id=10, role="comprador", email="ana@ticketwave.pe", full_name="Ana Pérez")

    # Seed two orders & confirm both payments: S/ 200.00 (2 tickets) + S/ 150.00 (3 tickets)
    tickets_gw.seed_order(order_id=601, buyer_user_id=10, event_id=1, organizer_id=2, subtotal_amount=200.0, quantity=2)
    tickets_gw.seed_order(order_id=602, buyer_user_id=10, event_id=1, organizer_id=2, subtotal_amount=150.0, quantity=3)

    p1 = client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={"order_id": 601, "payment_method": "yape", "operation_number": "OP-601", "amount": 200.0},
    ).json()["payment"]
    p2 = client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={"order_id": 602, "payment_method": "plin", "operation_number": "OP-602", "amount": 150.0},
    ).json()["payment"]

    # Before refund: net_revenue_total == 350.0, tickets_sold == 5
    kpis_before = client.get("/api/payments/dashboard/kpis", headers=auth_header(admin_token)).json()
    assert kpis_before["net_revenue_total"] == 350.0
    assert kpis_before["tickets_sold"] == 5
    assert kpis_before["refunds_count"] == 0

    # Non-admin roles MUST receive 403 Forbidden (BR-07 & RF-26)
    for forbidden_token in (org_token, val_token, buyer_token):
        resp_403 = client.post(
            f"/api/payments/{p1['id']}/refund",
            headers=auth_header(forbidden_token),
            json={"reason": "Cliente solicitó devolución por fuerza mayor"},
        )
        assert resp_403.status_code == 403

    # Admin without reason or blank/short reason -> 422 Unprocessable Entity (BR-05)
    for bad_payload in ({}, {"reason": ""}, {"reason": "     "}, {"reason": "abc"}):
        resp_422 = client.post(
            f"/api/payments/{p1['id']}/refund",
            headers=auth_header(admin_token),
            json=bad_payload,
        )
        assert resp_422.status_code == 422

    # Admin executes valid refund on p1 (S/ 200.00, 2 tickets)
    refund_resp = client.post(
        f"/api/payments/{p1['id']}/refund",
        headers=auth_header(admin_token),
        json={"reason": "Solicitud de reembolso por duplicidad de compra"},
    )
    assert refund_resp.status_code == 200, refund_resp.text
    rdata = refund_resp.json()
    assert rdata["payment"]["status"] == "reembolsado"
    assert rdata["refund"]["reason"] == "Solicitud de reembolso por duplicidad de compra"
    assert rdata["refund"]["refunded_by_user_id"] == 1
    assert rdata["refund"]["refunded_by_name"] == "Admin Root"
    assert rdata["capacity_released"] is True
    assert rdata["invalidated_tickets_count"] == 2

    # Verify tickets-service /refund was called and auth-service audit log recorded
    assert len(tickets_gw.refund_calls) == 1
    assert tickets_gw.refund_calls[0]["order_id"] == 601
    refund_audits = [a for a in auth_gw.audit_logs if a["action"] == "PAYMENT_REFUNDED"]
    assert len(refund_audits) == 1
    assert "duplicidad" in refund_audits[0]["details"]

    # Second refund attempt on same payment -> 409 Conflict
    dup_resp = client.post(
        f"/api/payments/{p1['id']}/refund",
        headers=auth_header(admin_token),
        json={"reason": "Intento duplicado de reembolso"},
    )
    assert dup_resp.status_code == 409

    # BR-05 CRITICAL CHECK: Refunded p1 (S/ 200) is EXCLUDED from net KPIs, 6-month charts, and sales report!
    kpis_after = client.get("/api/payments/dashboard/kpis", headers=auth_header(admin_token)).json()
    assert kpis_after["net_revenue_total"] == 150.0
    assert kpis_after["net_revenue_month"] == 150.0
    assert kpis_after["tickets_sold"] == 3
    assert kpis_after["refunds_count"] == 1
    assert kpis_after["refunds_total_amount"] == 200.0

    charts = client.get("/api/payments/dashboard/charts", headers=auth_header(admin_token)).json()
    assert len(charts["monthly_last_6_months"]) == 6
    assert charts["monthly_last_6_months"][-1]["net_revenue"] == 150.0
    assert charts["monthly_last_6_months"][-1]["tickets_sold"] == 3
    yape_entry = next(m for m in charts["by_payment_method"] if m["payment_method"] == "yape")
    plin_entry = next(m for m in charts["by_payment_method"] if m["payment_method"] == "plin")
    assert yape_entry["net_revenue"] == 0.0
    assert plin_entry["net_revenue"] == 150.0

    sales_report = client.get(
        "/api/payments/reports/sales?report_type=sales", headers=auth_header(admin_token)
    ).json()
    assert sales_report["summary"]["net_revenue_total"] == 150.0
    assert len(sales_report["rows"]) == 1
    assert sales_report["rows"][0]["payment_id"] == p2["id"]

    refunds_report = client.get(
        "/api/payments/reports/sales?report_type=refunds", headers=auth_header(admin_token)
    ).json()
    assert refunds_report["summary"]["refunds_total_amount"] == 200.0
    assert len(refunds_report["rows"]) == 1
    assert refunds_report["rows"][0]["reason"] == "Solicitud de reembolso por duplicidad de compra"


def test_refund_on_finished_event_records_capacity_not_released(test_env):
    client = test_env["client"]
    tickets_gw = test_env["tickets"]
    admin_token, _ = make_jwt(user_id=1, role="admin")
    buyer_token, _ = make_jwt(user_id=10, role="comprador")

    tickets_gw.seed_order(order_id=610, buyer_user_id=10, subtotal_amount=80.0, quantity=1)
    p = client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={"order_id": 610, "payment_method": "tarjeta", "operation_number": "OP-610", "amount": 80.0},
    ).json()["payment"]

    # Simulate tickets-service / events-service returning capacity_released=False for finished event
    tickets_gw.refund_capacity_released = False
    resp = client.post(
        f"/api/payments/{p['id']}/refund",
        headers=auth_header(admin_token),
        json={"reason": "Compensación post-evento por fallo técnico"},
    )
    assert resp.status_code == 200
    assert resp.json()["capacity_released"] is False
    assert resp.json()["refund"]["capacity_released"] is False
