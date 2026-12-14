"""Tests for RF-28 (KPIs), RF-29 (6-month charts), RF-30 (Excel/PDF reports), and RF-31 (Settings + Logo)."""
from __future__ import annotations

import io

from openpyxl import load_workbook
from PIL import Image

from tests.conftest import TEST_INTERNAL_TOKEN, auth_header, make_jwt


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), color=(37, 99, 235)).save(buf, format="PNG")
    return buf.getvalue()


def test_dashboard_kpis_charts_and_organizer_scoping(test_env):
    client = test_env["client"]
    tickets_gw = test_env["tickets"]

    admin_token, _ = make_jwt(user_id=1, role="admin")
    org2_token, _ = make_jwt(user_id=2, role="organizador")
    buyer_token, _ = make_jwt(user_id=10, role="comprador")
    val_token, _ = make_jwt(user_id=3, role="validador")

    # Seed orders across two organizers (organizer 2 and organizer 3)
    tickets_gw.seed_order(order_id=801, buyer_user_id=10, event_id=1, organizer_id=2, event_title="Concierto A", subtotal_amount=300.0, quantity=3)
    tickets_gw.seed_order(order_id=802, buyer_user_id=10, event_id=2, organizer_id=3, event_title="Teatro B", subtotal_amount=120.0, quantity=2)

    assert (
        client.post(
            "/api/payments",
            headers=auth_header(buyer_token),
            json={"order_id": 801, "payment_method": "yape", "operation_number": "OP-801", "amount": 300.0},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/payments",
            headers=auth_header(buyer_token),
            json={"order_id": 802, "payment_method": "tarjeta", "operation_number": "OP-802", "amount": 120.0},
        ).status_code
        == 201
    )

    # Buyer and validator blocked from dashboard -> 403
    assert client.get("/api/payments/dashboard/kpis", headers=auth_header(buyer_token)).status_code == 403
    assert client.get("/api/payments/dashboard/charts", headers=auth_header(val_token)).status_code == 403

    # Admin sees global totals (300 + 120 = 420, 5 tickets)
    admin_kpis = client.get("/api/payments/dashboard/kpis", headers=auth_header(admin_token)).json()
    assert admin_kpis["net_revenue_total"] == 420.0
    assert admin_kpis["tickets_sold"] == 5
    assert admin_kpis["active_events_count"] == 4
    assert admin_kpis["average_occupancy_pct"] == 72.5

    # Organizer 2 sees ONLY own events (300, 3 tickets)
    org2_kpis = client.get("/api/payments/dashboard/kpis", headers=auth_header(org2_token)).json()
    assert org2_kpis["net_revenue_total"] == 300.0
    assert org2_kpis["tickets_sold"] == 3
    assert org2_kpis["active_events_count"] == 2
    assert org2_kpis["average_occupancy_pct"] == 80.0

    # Charts return exactly 6 months + event breakdown + all 4 payment methods
    charts = client.get("/api/payments/dashboard/charts", headers=auth_header(admin_token)).json()
    assert len(charts["monthly_last_6_months"]) == 6
    assert charts["monthly_last_6_months"][-1]["net_revenue"] == 420.0
    assert len(charts["by_event"]) == 2
    assert charts["by_event"][0]["event_title"] == "Concierto A"
    assert len(charts["by_payment_method"]) == 4


def test_reports_preview_excel_and_pdf_exports_rf30(test_env):
    client = test_env["client"]
    tickets_gw = test_env["tickets"]
    admin_token, _ = make_jwt(user_id=1, role="admin")
    buyer_token, _ = make_jwt(user_id=10, role="comprador")

    tickets_gw.seed_order(order_id=901, buyer_user_id=10, event_id=1, organizer_id=2, subtotal_amount=250.0, quantity=2)
    client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={"order_id": 901, "payment_method": "transferencia", "operation_number": "OP-901", "amount": 250.0},
    )

    tickets_gw.attendance_rows = [
        {
            "ticket_code": "TW-AAAA1111-BBBB",
            "event_id": 1,
            "organizer_id": 2,
            "event_title": "Festival Rock Lima 2026",
            "zone_name": "VIP",
            "attendee_name": "Ana Pérez",
            "attendee_dni": "12345678",
            "status": "usado",
            "checked_in_at": "14/12/2026 19:30:00",
            "checked_in_by_name": "Validador 1",
        },
        {
            "ticket_code": "TW-AAAA2222-CCCC",
            "event_id": 1,
            "organizer_id": 2,
            "event_title": "Festival Rock Lima 2026",
            "zone_name": "VIP",
            "attendee_name": "Carlos Ruiz",
            "attendee_dni": "87654321",
            "status": "emitido",
            "checked_in_at": None,
            "checked_in_by_name": None,
        },
    ]

    # Preview attendance report
    att_resp = client.get(
        "/api/payments/reports/sales?report_type=attendance&event_id=1",
        headers=auth_header(admin_token),
    )
    assert att_resp.status_code == 200
    assert att_resp.json()["summary"]["total_records"] == 2
    assert att_resp.json()["summary"]["checked_in_count"] == 1
    assert att_resp.json()["summary"]["pending_count"] == 1

    # Export Excel (.xlsx) for sales and parse with openpyxl to prove validity
    xlsx_resp = client.get(
        "/api/payments/reports/export/excel?report_type=sales&payment_method=transferencia",
        headers=auth_header(admin_token),
    )
    assert xlsx_resp.status_code == 200
    assert "spreadsheetml" in xlsx_resp.headers["content-type"]
    wb = load_workbook(io.BytesIO(xlsx_resp.content))
    ws = wb.active
    assert ws.title == "Ventas Netas"
    assert ws["A5"].value.startswith("B001-")
    assert ws["L5"].value == 250.0

    # Export Excel for attendance & refunds
    for rtype in ("attendance", "refunds"):
        r_xlsx = client.get(
            f"/api/payments/reports/export/excel?report_type={rtype}",
            headers=auth_header(admin_token),
        )
        assert r_xlsx.status_code == 200
        assert load_workbook(io.BytesIO(r_xlsx.content)) is not None

    # Export PDF for all 3 report types
    for rtype in ("sales", "attendance", "refunds"):
        pdf_resp = client.get(
            f"/api/payments/reports/export/pdf?report_type={rtype}",
            headers=auth_header(admin_token),
        )
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"].startswith("application/pdf")
        assert pdf_resp.content.startswith(b"%PDF-")


def test_platform_settings_and_logo_rf31(test_env):
    client = test_env["client"]
    admin_token, _ = make_jwt(user_id=1, role="admin")
    org_token, _ = make_jwt(user_id=2, role="organizador")

    # Public GET works without authentication
    pub = client.get("/api/payments/settings")
    assert pub.status_code == 200
    assert pub.json()["business_name"] == "TicketWave Perú"

    # Organizer cannot update settings or logo -> 403
    assert (
        client.put(
            "/api/payments/settings",
            headers=auth_header(org_token),
            json={"business_name": "Intruso SAC"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/payments/settings/logo",
            headers=auth_header(org_token),
            files={"file": ("logo.png", _png_bytes(), "image/png")},
        ).status_code
        == 403
    )

    # Invalid RUC (not 11 digits) -> 422
    assert (
        client.put(
            "/api/payments/settings",
            headers=auth_header(admin_token),
            json={"business_name": "Productora Andes", "ruc": "12345"},
        ).status_code
        == 422
    )

    # Admin updates settings with valid 11-digit RUC
    upd = client.put(
        "/api/payments/settings",
        headers=auth_header(admin_token),
        json={
            "business_name": "Productora Andes Live SAC",
            "ruc": "20555444333",
            "phone": "987654321",
            "address": "Av. Larco 450, Miraflores",
            "support_email": "hola@andeslive.pe",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["business_name"] == "Productora Andes Live SAC"
    assert upd.json()["ruc"] == "20555444333"

    # Admin uploads valid logo and rejects invalid file
    assert (
        client.post(
            "/api/payments/settings/logo",
            headers=auth_header(admin_token),
            files={"file": ("bad.png", b"plain text", "image/png")},
        ).status_code
        == 400
    )

    logo_ok = client.post(
        "/api/payments/settings/logo",
        headers=auth_header(admin_token),
        files={"file": ("logo.png", _png_bytes(), "image/png")},
    )
    assert logo_ok.status_code == 200
    logo_url = logo_ok.json()["logo_url"]
    assert logo_url.startswith("/api/payments/media/")

    # Internal settings reflects updated data & logo
    internal = client.get(
        "/api/payments/internal/settings",
        headers={"X-Internal-Token": TEST_INTERNAL_TOKEN},
    )
    assert internal.status_code == 200
    assert internal.json()["business_name"] == "Productora Andes Live SAC"
    assert internal.json()["logo_url"] == logo_url

    # Logo file is publicly served
    assert client.get(logo_url).status_code == 200
