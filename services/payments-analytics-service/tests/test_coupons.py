"""Tests for RF-27 (Coupons CRUD, validation, atomic limits) and BR-06 (immutability of paid orders)."""
from __future__ import annotations

from datetime import timedelta

from app.utils.time_utils import now_lima
from tests.conftest import auth_header, make_jwt


def test_coupon_crud_rbac_and_validation_rules(test_env):
    client = test_env["client"]
    org_token, _ = make_jwt(user_id=2, role="organizador")
    buyer_token, _ = make_jwt(user_id=10, role="comprador")
    val_token, _ = make_jwt(user_id=3, role="validador")

    now = now_lima()
    payload = {
        "code": "bienvenido15",
        "discount_type": "percentage",
        "discount_value": 15,
        "valid_from": (now - timedelta(hours=1)).isoformat(),
        "valid_until": (now + timedelta(days=7)).isoformat(),
        "max_uses": 5,
        "event_id": 1,
        "is_active": True,
    }

    # Buyer and validator cannot create or list coupons
    assert client.post("/api/payments/coupons", headers=auth_header(buyer_token), json=payload).status_code == 403
    assert client.get("/api/payments/coupons", headers=auth_header(val_token)).status_code == 403

    # Organizer creates percentage coupon (code normalized to uppercase)
    create_resp = client.post("/api/payments/coupons", headers=auth_header(org_token), json=payload)
    assert create_resp.status_code == 201
    coupon = create_resp.json()
    assert coupon["code"] == "BIENVENIDO15"
    assert coupon["discount_value"] == 15.0

    # Duplicate code -> 409 Conflict
    assert client.post("/api/payments/coupons", headers=auth_header(org_token), json=payload).status_code == 409

    # Validate coupon for matching event -> valid
    val_ok = client.post(
        "/api/payments/coupons/validate",
        headers=auth_header(buyer_token),
        json={"code": "bienvenido15", "event_id": 1, "subtotal": 200.0},
    )
    assert val_ok.status_code == 200
    assert val_ok.json()["valid"] is True
    assert val_ok.json()["discount_amount"] == 30.0
    assert val_ok.json()["final_amount"] == 170.0

    # Validate coupon for different event -> invalid
    val_wrong_event = client.post(
        "/api/payments/coupons/validate",
        headers=auth_header(buyer_token),
        json={"code": "BIENVENIDO15", "event_id": 99, "subtotal": 200.0},
    )
    assert val_wrong_event.status_code == 200
    assert val_wrong_event.json()["valid"] is False
    assert val_wrong_event.json()["discount_amount"] == 0.0


def test_coupon_atomic_limit_and_paid_order_immutability_br06(test_env):
    client = test_env["client"]
    tickets_gw = test_env["tickets"]
    admin_token, _ = make_jwt(user_id=1, role="admin")
    buyer_token, _ = make_jwt(user_id=10, role="comprador")

    now = now_lima()
    c_resp = client.post(
        "/api/payments/coupons",
        headers=auth_header(admin_token),
        json={
            "code": "FIJO40",
            "discount_type": "fixed",
            "discount_value": 40,
            "valid_from": (now - timedelta(hours=1)).isoformat(),
            "valid_until": (now + timedelta(days=3)).isoformat(),
            "max_uses": 1,
            "is_active": True,
        },
    )
    assert c_resp.status_code == 201
    coupon_id = c_resp.json()["id"]

    # First order uses FIJO40 (200 - 40 = 160) -> succeeds & consumes the 1 allowed use
    tickets_gw.seed_order(order_id=701, buyer_user_id=10, subtotal_amount=200.0)
    pay1 = client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={
            "order_id": 701,
            "payment_method": "yape",
            "operation_number": "OP-C1",
            "amount": 160.0,
            "coupon_code": "FIJO40",
        },
    )
    assert pay1.status_code == 201
    p1_id = pay1.json()["payment"]["id"]
    assert pay1.json()["payment"]["discount_amount"] == 40.0
    assert pay1.json()["payment"]["amount"] == 160.0

    # Second order with exhausted coupon -> 409 Conflict
    tickets_gw.seed_order(order_id=702, buyer_user_id=10, subtotal_amount=200.0)
    pay2 = client.post(
        "/api/payments",
        headers=auth_header(buyer_token),
        json={
            "order_id": 702,
            "payment_method": "yape",
            "operation_number": "OP-C2",
            "amount": 160.0,
            "coupon_code": "FIJO40",
        },
    )
    assert pay2.status_code == 409

    # BR-06: Edit and deactivate coupon -> already-paid payment p1 stays 100% immutable!
    patch_resp = client.patch(
        f"/api/payments/coupons/{coupon_id}",
        headers=auth_header(admin_token),
        json={"discount_value": 5, "max_uses": 10, "is_active": False},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["discount_value"] == 5.0
    assert patch_resp.json()["is_active"] is False

    p1_after = client.get(f"/api/payments/{p1_id}", headers=auth_header(admin_token)).json()
    assert p1_after["coupon_code"] == "FIJO40"
    assert p1_after["discount_amount"] == 40.0
    assert p1_after["amount"] == 160.0
