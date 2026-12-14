"""Tests for RF-23 (Payments), RF-24 (Vouchers + Magic Bytes), RF-25 (Receipt PDF), and BR-07 (Buyer isolation)."""
from __future__ import annotations

import io
from datetime import timedelta

from PIL import Image

from app.utils.time_utils import now_lima
from tests.conftest import auth_header, make_jwt


def _make_valid_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(79, 70, 229)).save(buf, format="PNG")
    return buf.getvalue()


def _make_valid_jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(15, 23, 42)).save(buf, format="JPEG")
    return buf.getvalue()


def _make_valid_webp_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(16, 185, 129)).save(buf, format="WEBP")
    return buf.getvalue()


def test_confirm_payment_all_methods_emits_tickets_and_audit(test_env):
    client = test_env["client"]
    tickets_gw = test_env["tickets"]
    auth_gw = test_env["auth"]

    buyer_token, _ = make_jwt(user_id=10, role="comprador", email="ana@ticketwave.pe", full_name="Ana Pérez")

    for idx, method in enumerate(("yape", "plin", "tarjeta", "transferencia"), start=1):
        order_id = 200 + idx
        tickets_gw.seed_order(
            order_id=order_id,
            order_code=f"ORD-20261214-{order_id}",
            buyer_user_id=10,
            subtotal_amount=120.0,
            quantity=2,
        )
        resp = client.post(
            "/api/payments",
            headers=auth_header(buyer_token),
            json={
                "order_id": order_id,
                "payment_method": method,
                "operation_number": f"OP-{method.upper()}-{idx:04d}",
                "amount": 120.0,
            },
        )
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["payment"]["status"] == "confirmado"
        assert data["payment"]["payment_method"] == method
        assert data["payment"]["receipt_number"].startswith("B001-")
        assert len(data["tickets"]) == 2

    confirmed_audits = [a for a in auth_gw.audit_logs if a["action"] == "PAYMENT_CONFIRMED"]
    assert len(confirmed_audits) == 4


def test_payment_rejects_inexact_amount_and_invalid_order_states(test_env):
    client = test_env["client"]
    tickets_gw = test_env["tickets"]
    buyer_token, _ = make_jwt(user_id=10, role="comprador")

    # 1. Exact amount mismatch -> 400
    tickets_gw.seed_order(order_id=301, buyer_user_id=10, subtotal_amount=150.0)
    resp = client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={
            "order_id": 301,
            "payment_method": "yape",
            "operation_number": "OP-WRONG-1",
            "amount": 149.99,
        },
    )
    assert resp.status_code == 400
    assert "monto" in resp.json()["detail"].lower()

    # 2. Expired reservation -> 409
    tickets_gw.seed_order(order_id=302, buyer_user_id=10, subtotal_amount=100.0, expires_in_minutes=-2)
    resp_exp = client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={
            "order_id": 302,
            "payment_method": "plin",
            "operation_number": "OP-EXP-1",
            "amount": 100.0,
        },
    )
    assert resp_exp.status_code == 409

    # 3. Order already paid/cancelled -> 409
    tickets_gw.seed_order(order_id=303, buyer_user_id=10, subtotal_amount=100.0, status="cancelada")
    resp_cancel = client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={
            "order_id": 303,
            "payment_method": "tarjeta",
            "operation_number": "OP-CAN-1",
            "amount": 100.0,
        },
    )
    assert resp_cancel.status_code == 409

    # 4. Missing order -> 404
    resp_404 = client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={
            "order_id": 99999,
            "payment_method": "yape",
            "operation_number": "OP-404",
            "amount": 50.0,
        },
    )
    assert resp_404.status_code == 404


def test_payment_rollback_when_tickets_service_rejects_confirmation(test_env):
    client = test_env["client"]
    tickets_gw = test_env["tickets"]
    admin_token, _ = make_jwt(user_id=1, role="admin")
    buyer_token, _ = make_jwt(user_id=10, role="comprador")

    now = now_lima()
    client.post(
        "/api/payments/coupons",
        headers=auth_header(admin_token),
        json={
            "code": "ROLLBACK10",
            "discount_type": "fixed",
            "discount_value": 10,
            "valid_from": (now - timedelta(hours=1)).isoformat(),
            "valid_until": (now + timedelta(days=2)).isoformat(),
            "max_uses": 1,
        },
    )

    tickets_gw.seed_order(order_id=310, buyer_user_id=10, subtotal_amount=100.0)
    tickets_gw.fail_confirm_with_409 = True

    resp = client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={
            "order_id": 310,
            "payment_method": "yape",
            "operation_number": "OP-ROLLBACK",
            "amount": 90.0,
            "coupon_code": "ROLLBACK10",
        },
    )
    assert resp.status_code == 409

    # Verify payment was NOT persisted AND coupon use was NOT consumed!
    payments = client.get("/api/payments", headers=auth_header(admin_token)).json()
    assert payments == []
    coupons = client.get("/api/payments/coupons", headers=auth_header(admin_token)).json()
    assert coupons[0]["current_uses"] == 0


def test_voucher_magic_bytes_serving_and_receipt_pdf(test_env):
    client = test_env["client"]
    tickets_gw = test_env["tickets"]
    admin_token, _ = make_jwt(user_id=1, role="admin")
    buyer_token, _ = make_jwt(user_id=10, role="comprador", full_name="Ana Pérez")

    # Upload logo first so receipt PDF exercises logo embedding too
    logo_resp = client.post(
        "/api/payments/settings/logo",
        headers=auth_header(admin_token),
        files={"file": ("logo.png", _make_valid_png_bytes(), "image/png")},
    )
    assert logo_resp.status_code == 200

    tickets_gw.seed_order(order_id=401, buyer_user_id=10, subtotal_amount=180.0, quantity=2)
    pay_resp = client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={
            "order_id": 401,
            "payment_method": "yape",
            "operation_number": "YAPE-998877",
            "amount": 180.0,
        },
    )
    assert pay_resp.status_code == 201
    payment_id = pay_resp.json()["payment"]["id"]

    # Reject fake .exe / text masquerading as .png
    bad_resp = client.post(
        f"/api/payments/{payment_id}/voucher",
        headers=auth_header(buyer_token),
        files={"file": ("fake.png", b"MZ\x90\x00not-a-real-image", "image/png")},
    )
    assert bad_resp.status_code == 400

    # Reject > 5 MB file
    oversize_resp = client.post(
        f"/api/payments/{payment_id}/voucher",
        headers=auth_header(buyer_token),
        files={"file": ("big.png", b"\x89PNG\r\n\x1a\n" + b"0" * (5 * 1024 * 1024 + 10), "image/png")},
    )
    assert oversize_resp.status_code == 400

    # Accept valid PNG, JPEG, and WEBP
    for fname, blob, expected_mime in (
        ("v1.png", _make_valid_png_bytes(), "image/png"),
        ("v2.jpg", _make_valid_jpeg_bytes(), "image/jpeg"),
        ("v3.webp", _make_valid_webp_bytes(), "image/webp"),
    ):
        ok_resp = client.post(
            f"/api/payments/{payment_id}/voucher",
            headers=auth_header(buyer_token),
            files={"file": (fname, blob, expected_mime)},
        )
        assert ok_resp.status_code == 200
        voucher_url = ok_resp.json()["voucher_url"]
        assert voucher_url.startswith("/api/payments/media/")

        media_resp = client.get(voucher_url)
        assert media_resp.status_code == 200
        assert media_resp.headers["content-type"].startswith(expected_mime)

    # Path traversal rejected with 404
    assert client.get("/api/payments/media/..%2F..%2Fetc%2Fpasswd").status_code == 404

    # Download Receipt PDF (RF-25)
    pdf_resp = client.get(f"/api/payments/{payment_id}/receipt/pdf", headers=auth_header(buyer_token))
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"].startswith("application/pdf")
    assert pdf_resp.content.startswith(b"%PDF-")
    assert len(pdf_resp.content) > 500


def test_buyer_isolation_and_validator_blocked_br07(test_env):
    client = test_env["client"]
    tickets_gw = test_env["tickets"]

    buyer_a, _ = make_jwt(user_id=10, role="comprador", email="a@ticketwave.pe")
    buyer_b, _ = make_jwt(user_id=11, role="comprador", email="b@ticketwave.pe")
    validator_token, _ = make_jwt(user_id=30, role="validador", email="val@ticketwave.pe")

    tickets_gw.seed_order(order_id=501, buyer_user_id=10, subtotal_amount=100.0)

    # Buyer B cannot pay Buyer A's order
    assert (
        client.post(
            "/api/payments",
            headers=auth_header(buyer_b),
            json={"order_id": 501, "payment_method": "yape", "operation_number": "OP-1", "amount": 100.0},
        ).status_code
        == 403
    )

    # Validator cannot register payments
    assert (
        client.post(
            "/api/payments",
            headers=auth_header(validator_token),
            json={"order_id": 501, "payment_method": "yape", "operation_number": "OP-2", "amount": 100.0},
        ).status_code
        == 403
    )

    # Buyer A pays successfully
    pay = client.post(
        "/api/payments",
        headers=auth_header(buyer_a),
        json={"order_id": 501, "payment_method": "yape", "operation_number": "OP-A1", "amount": 100.0},
    ).json()["payment"]

    # Buyer B cannot read payment, upload voucher, or download PDF of Buyer A
    assert client.get(f"/api/payments/{pay['id']}", headers=auth_header(buyer_b)).status_code == 403
    assert client.get(f"/api/payments/{pay['id']}/receipt/pdf", headers=auth_header(buyer_b)).status_code == 403
    assert (
        client.post(
            f"/api/payments/{pay['id']}/voucher",
            headers=auth_header(buyer_b),
            files={"file": ("v.png", _make_valid_png_bytes(), "image/png")},
        ).status_code
        == 403
    )
    # Buyer B list only returns own payments (empty)
    assert client.get("/api/payments", headers=auth_header(buyer_b)).json() == []
