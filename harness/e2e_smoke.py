"""TicketWave Multi-Service End-to-End Acceptance Suite (Gate 2 Local & Gate 3 EKS).

Verifies all 4 microservices, Frontend SPA, Nginx Gateway/Ingress routing,
internal endpoint blocking, performance SLO (< 2s), and all 7 Key Business Rules
(BR-01 .. BR-07) through a single Gateway base URL.

Usage:
    python harness/e2e_smoke.py
    python harness/e2e_smoke.py --base-url http://127.0.0.1:8080
    E2E_BASE_URL=http://<eks-alb-or-nlb> python harness/e2e_smoke.py
"""
from __future__ import annotations

import argparse
import base64
import os
import random
import secrets
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

LIMA_TZ = timezone(timedelta(hours=-5))

# Valid 1x1 transparent PNG (67 bytes, valid signature + IHDR + IDAT + IEND)
VALID_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


class E2ERunner:
    """Stateful, idempotent E2E runner with unique per-run identifiers and timing metrics."""

    def __init__(self, base_url: str, admin_email: str, admin_password: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.admin_email = admin_email
        self.admin_password = admin_password
        self.client = httpx.Client(base_url=self.base_url, timeout=30.0, follow_redirects=True)
        self.run_tag = f"{int(time.time())}_{secrets.token_hex(3)}"
        self._used_dnis: set[str] = set()
        self._used_phones: set[str] = set()
        self.timings_ms: dict[str, float] = {}
        self.passed_steps: list[str] = []

    def close(self) -> None:
        self.client.close()

    def unique_dni(self) -> str:
        while True:
            val = f"{random.randint(20000000, 89999999)}"
            if val not in self._used_dnis:
                self._used_dnis.add(val)
                return val

    def unique_phone(self) -> str:
        while True:
            val = f"9{random.randint(10000000, 99999999)}"
            if val not in self._used_phones:
                self._used_phones.add(val)
                return val

    def unique_email(self, prefix: str) -> str:
        return f"{prefix}.{self.run_tag}@ticketwave-e2e.pe"

    @staticmethod
    def auth_headers(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    def req(
        self,
        method: str,
        path: str,
        *,
        expected: int | tuple[int, ...] = 200,
        token: str | None = None,
        metric_name: str | None = None,
        max_ms: float | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        headers = dict(kwargs.pop("headers", {}) or {})
        if token:
            headers["Authorization"] = f"Bearer {token}"

        t0 = time.perf_counter()
        resp = self.client.request(method, path, headers=headers, **kwargs)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        if metric_name:
            self.timings_ms[metric_name] = round(elapsed_ms, 2)

        expected_tuple = (expected,) if isinstance(expected, int) else expected
        if resp.status_code not in expected_tuple:
            body_preview = resp.text[:600] if resp.text else repr(resp.content[:200])
            raise AssertionError(
                f"{method} {path} returned {resp.status_code}, expected {expected_tuple}. "
                f"Body: {body_preview}"
            )

        if max_ms is not None and elapsed_ms > max_ms:
            raise AssertionError(
                f"{method} {path} exceeded latency SLO: {elapsed_ms:.1f}ms > {max_ms:.1f}ms"
            )
        return resp

    def mark_pass(self, step_name: str, detail: str = "") -> None:
        self.passed_steps.append(step_name)
        suffix = f" — {detail}" if detail else ""
        print(f"  [PASS] {step_name}{suffix}")

    def run_all(self) -> None:
        print(f"=== TICKETWAVE E2E SMOKE SUITE (base_url={self.base_url}, run={self.run_tag}) ===")

        # ------------------------------------------------------------------
        # 1. Gateway, Frontend, Probes & Internal Route Blocking
        # ------------------------------------------------------------------
        r_front = self.req("GET", "/", expected=200, metric_name="GET /", max_ms=2000.0)
        assert '<div id="root">' in r_front.text, "Frontend index.html missing <div id=\"root\">"
        assert "whatsapp" not in r_front.text.lower(), "Forbidden WhatsApp reference found in Frontend HTML"

        for svc_prefix, svc_name in (
            ("auth", "auth-service"),
            ("events", "events-service"),
            ("tickets", "tickets-service"),
            ("payments", "payments-analytics-service"),
        ):
            hz = self.req("GET", f"/api/{svc_prefix}/healthz", expected=200).json()
            assert hz["status"] == "ok", f"{svc_name} healthz status != ok: {hz}"
            assert hz["timezone"] == "America/Lima", f"{svc_name} timezone != America/Lima: {hz}"

            rz = self.req("GET", f"/api/{svc_prefix}/readyz", expected=200).json()
            assert rz["status"] == "ready", f"{svc_name} readyz status != ready: {rz}"
            assert rz["database"] == "connected", f"{svc_name} database != connected: {rz}"

        # Gateway/Ingress MUST block external access to /api/*/internal/*
        self.req("GET", "/api/events/internal/summary", expected=403)
        self.req(
            "POST",
            "/api/auth/internal/audit-logs",
            expected=403,
            json={"service_name": "external", "action": "SPOOF", "entity_type": "test"},
        )
        self.req("GET", "/api/payments/internal/settings", expected=403)
        self.mark_pass(
            "Gateway, Frontend & Probes",
            f"GET /={self.timings_ms['GET /']:.1f}ms, 4/4 healthz+readyz OK, /internal/* blocked 403",
        )

        # ------------------------------------------------------------------
        # 2. BR-07 (Part 1): Auth, Roles, Lockout 423 + Admin Unlock & RBAC
        # ------------------------------------------------------------------
        admin_login = self.req(
            "POST",
            "/api/auth/login",
            expected=200,
            json={"email": self.admin_email, "password": self.admin_password},
        ).json()
        admin_token = admin_login["access_token"]
        assert admin_login["user"]["role"] == "admin"

        org_email = self.unique_email("org")
        org_pass = "Organizador2026!"
        self.req(
            "POST",
            "/api/auth/users",
            expected=201,
            token=admin_token,
            json={
                "full_name": "Organizador E2E TicketWave",
                "dni": self.unique_dni(),
                "phone": self.unique_phone(),
                "email": org_email,
                "password": org_pass,
                "role": "organizador",
            },
        )
        org_token = self.req(
            "POST",
            "/api/auth/login",
            expected=200,
            json={"email": org_email, "password": org_pass},
        ).json()["access_token"]

        val_email = self.unique_email("val")
        val_pass = "Validador2026!"
        self.req(
            "POST",
            "/api/auth/users",
            expected=201,
            token=admin_token,
            json={
                "full_name": "Validador Puerta E2E",
                "dni": self.unique_dni(),
                "phone": self.unique_phone(),
                "email": val_email,
                "password": val_pass,
                "role": "validador",
            },
        )
        val_token = self.req(
            "POST",
            "/api/auth/login",
            expected=200,
            json={"email": val_email, "password": val_pass},
        ).json()["access_token"]

        buyer_a_email = self.unique_email("buyera")
        buyer_a_dni = self.unique_dni()
        buyer_a = self.req(
            "POST",
            "/api/auth/register",
            expected=201,
            json={
                "full_name": "Comprador Alpha E2E",
                "dni": buyer_a_dni,
                "phone": self.unique_phone(),
                "email": buyer_a_email,
                "password": "CompradorA2026!",
            },
        ).json()
        buyer_a_token = buyer_a["access_token"]
        assert buyer_a["user"]["role"] == "comprador"

        buyer_b_email = self.unique_email("buyerb")
        buyer_b = self.req(
            "POST",
            "/api/auth/register",
            expected=201,
            json={
                "full_name": "Comprador Beta E2E",
                "dni": self.unique_dni(),
                "phone": self.unique_phone(),
                "email": buyer_b_email,
                "password": "CompradorB2026!",
            },
        ).json()
        buyer_b_token = buyer_b["access_token"]

        # Dedicated user for 5-failure lockout (423 Locked) + Admin unlock
        lock_email = self.unique_email("locktest")
        lock_pass = "LockTest2026!"
        lock_reg = self.req(
            "POST",
            "/api/auth/register",
            expected=201,
            json={
                "full_name": "Usuario Bloqueo E2E",
                "dni": self.unique_dni(),
                "phone": self.unique_phone(),
                "email": lock_email,
                "password": lock_pass,
            },
        ).json()
        lock_user_id = lock_reg["user"]["id"]

        for attempt in range(1, 5):
            self.req(
                "POST",
                "/api/auth/login",
                expected=401,
                json={"email": lock_email, "password": f"WrongPass{attempt}!"},
            )
        # 5th consecutive failure locks account -> 423 Locked
        self.req(
            "POST",
            "/api/auth/login",
            expected=423,
            json={"email": lock_email, "password": "WrongPass5!"},
        )
        # Even valid password stays locked -> 423 Locked
        self.req(
            "POST",
            "/api/auth/login",
            expected=423,
            json={"email": lock_email, "password": lock_pass},
        )
        # Admin unlocks account -> login succeeds
        unlocked = self.req(
            "POST",
            f"/api/auth/users/{lock_user_id}/unlock",
            expected=200,
            token=admin_token,
        ).json()
        assert unlocked["failed_login_attempts"] == 0
        assert unlocked["locked_until"] is None
        self.req(
            "POST",
            "/api/auth/login",
            expected=200,
            json={"email": lock_email, "password": lock_pass},
        )

        # RBAC denials before creating events
        now_lima = datetime.now(LIMA_TZ)
        event_start = (now_lima + timedelta(days=30)).isoformat()
        event_end = (now_lima + timedelta(days=30, hours=4)).isoformat()

        sample_event_payload = {
            "title": f"Festival Rock Lima E2E {self.run_tag}",
            "description": "Concierto de prueba multi-servicio para validar reglas TicketWave.",
            "category": "concierto",
            "start_at": event_start,
            "end_at": event_end,
            "venue": "Estadio Nacional",
            "address": "Calle José Díaz s/n, Cercado de Lima",
            "city": "Lima",
            "status": "borrador",
            "zones": [
                {"name": "Zona A VIP", "price": 100.00, "total_capacity": 2, "max_per_order": 2},
                {"name": "Zona B General", "price": 50.00, "total_capacity": 3, "max_per_order": 3},
            ],
        }
        self.req("POST", "/api/events", expected=403, token=val_token, json=sample_event_payload)
        self.req("POST", "/api/events", expected=403, token=buyer_a_token, json=sample_event_payload)
        self.req("GET", "/api/auth/users", expected=403, token=buyer_a_token)
        self.req("GET", "/api/payments/dashboard/kpis", expected=403, token=buyer_a_token)
        self.mark_pass(
            "BR-07 (Auth, Lockout 423, Unlock & RBAC)",
            "5 failed logins -> 423, admin unlock -> 200, validador/comprador forbidden 403",
        )

        # ------------------------------------------------------------------
        # 3. BR-01: Event Creation, Public Catalog, Zero Overselling & Auto agotado
        # ------------------------------------------------------------------
        created_event = self.req(
            "POST",
            "/api/events",
            expected=201,
            token=org_token,
            json=sample_event_payload,
        ).json()
        event_id = created_event["id"]
        zones_by_name = {z["name"]: z for z in created_event["zones"]}
        zone_a_id = zones_by_name["Zona A VIP"]["id"]
        zone_b_id = zones_by_name["Zona B General"]["id"]
        assert created_event["status"] == "borrador"

        pub_event = self.req(
            "PATCH",
            f"/api/events/{event_id}/status",
            expected=200,
            token=org_token,
            json={"status": "publicado"},
        ).json()
        assert pub_event["status"] == "publicado"

        # Public catalog without authentication + latency SLO (< 2s) + no WhatsApp
        r_catalog = self.req(
            "GET",
            "/api/events/public",
            expected=200,
            metric_name="GET /api/events/public",
            max_ms=2000.0,
        )
        assert "whatsapp" not in r_catalog.text.lower(), "Forbidden WhatsApp reference in public catalog"
        catalog_items = r_catalog.json()
        matched_event = next((e for e in catalog_items if e["id"] == event_id), None)
        assert matched_event is not None, f"Published event {event_id} missing from public catalog"
        assert matched_event["share_path"] == f"/eventos/{event_id}"

        # Buyer A reserves 2 in Zone A (capacity 2 -> 0)
        order_a = self.req(
            "POST",
            "/api/tickets/orders",
            expected=201,
            token=buyer_a_token,
            json={
                "event_id": event_id,
                "zone_id": zone_a_id,
                "quantity": 2,
                "attendee_name": "Comprador Alpha E2E",
                "attendee_dni": buyer_a_dni,
            },
        ).json()
        order_a_id = order_a["id"]
        assert order_a["status"] == "pendiente_pago"
        assert float(order_a["unit_price"]) == 100.0
        assert float(order_a["total_amount"]) == 200.0

        ev_after_a = self.req("GET", f"/api/events/public/{event_id}", expected=200).json()
        za_state = next(z for z in ev_after_a["zones"] if z["id"] == zone_a_id)
        assert za_state["available_capacity"] == 0, f"Zone A should be 0, got {za_state}"

        # Buyer B tries to reserve 1 in Zone A -> 409 Conflict (Zero Overselling)
        self.req(
            "POST",
            "/api/tickets/orders",
            expected=409,
            token=buyer_b_token,
            json={"event_id": event_id, "zone_id": zone_a_id, "quantity": 1},
        )

        # Buyer B reserves all 3 in Zone B -> event auto-transitions to agotado
        order_b_cancel = self.req(
            "POST",
            "/api/tickets/orders",
            expected=201,
            token=buyer_b_token,
            json={"event_id": event_id, "zone_id": zone_b_id, "quantity": 3},
        ).json()
        order_b_cancel_id = order_b_cancel["id"]

        ev_agotado = self.req("GET", f"/api/events/public/{event_id}", expected=200).json()
        assert ev_agotado["status"] == "agotado", f"Expected agotado, got {ev_agotado['status']}"
        assert ev_agotado["available_capacity"] == 0
        self.mark_pass(
            "BR-01 (Zero Overselling & Auto agotado)",
            f"GET /api/events/public={self.timings_ms['GET /api/events/public']:.1f}ms, 409 on oversell, status=agotado",
        )

        # ------------------------------------------------------------------
        # 4. BR-04: Cancellation Releases Capacity & Restores publicado
        # ------------------------------------------------------------------
        cancelled = self.req(
            "POST",
            f"/api/tickets/orders/{order_b_cancel_id}/cancel",
            expected=200,
            token=buyer_b_token,
        ).json()
        assert cancelled["status"] == "cancelada"

        ev_restored = self.req("GET", f"/api/events/public/{event_id}", expected=200).json()
        zb_restored = next(z for z in ev_restored["zones"] if z["id"] == zone_b_id)
        assert zb_restored["available_capacity"] == 3, f"Expected Zone B available=3, got {zb_restored}"
        assert ev_restored["status"] == "publicado", f"Expected publicado, got {ev_restored['status']}"
        self.mark_pass(
            "BR-04 (Cancellation Releases Capacity)",
            "Zone B restored to 3/3 and event recovered agotado -> publicado",
        )

        # ------------------------------------------------------------------
        # 5. Coupons, Exact Payment, Voucher, PDF Receipt, QR PNG & Ticket PDF
        # ------------------------------------------------------------------
        coupon_code = f"E2E20{secrets.token_hex(3).upper()}"
        coupon = self.req(
            "POST",
            "/api/payments/coupons",
            expected=201,
            token=admin_token,
            json={
                "code": coupon_code,
                "discount_type": "percentage",
                "discount_value": 20,
                "valid_from": (now_lima - timedelta(hours=1)).isoformat(),
                "valid_until": (now_lima + timedelta(days=5)).isoformat(),
                "max_uses": 5,
                "event_id": event_id,
                "is_active": True,
            },
        ).json()
        assert coupon["code"] == coupon_code

        coupon_val = self.req(
            "POST",
            "/api/payments/coupons/validate",
            expected=200,
            token=buyer_a_token,
            json={"code": coupon_code, "event_id": event_id, "subtotal": 100.0},
        ).json()
        assert coupon_val["valid"] is True
        assert float(coupon_val["discount_amount"]) == 20.0
        assert float(coupon_val["final_amount"]) == 80.0

        # Buyer A creates discounted Zone B order (2 x 50 = 100, -20% = 80.00)
        order_b_paid = self.req(
            "POST",
            "/api/tickets/orders",
            expected=201,
            token=buyer_a_token,
            json={
                "event_id": event_id,
                "zone_id": zone_b_id,
                "quantity": 2,
                "attendee_name": "Comprador Alpha Zona B",
                "attendee_dni": buyer_a_dni,
                "coupon_code": coupon_code,
            },
        ).json()
        order_b_paid_id = order_b_paid["id"]
        assert float(order_b_paid["subtotal_amount"]) == 100.0
        assert float(order_b_paid["discount_amount"]) == 20.0
        assert float(order_b_paid["total_amount"]) == 80.0

        # Reject inexact payment amount -> 400
        self.req(
            "POST",
            "/api/payments",
            expected=400,
            token=buyer_a_token,
            json={
                "order_id": order_b_paid_id,
                "payment_method": "yape",
                "operation_number": f"YAPE-BAD-{self.run_tag}",
                "amount": 79.00,
                "coupon_code": coupon_code,
            },
        )

        # Pay exact discounted amount (80.00) via Yape -> 201 + 2 emitted tickets
        pay_b_resp = self.req(
            "POST",
            "/api/payments",
            expected=201,
            token=buyer_a_token,
            json={
                "order_id": order_b_paid_id,
                "payment_method": "yape",
                "operation_number": f"YAPE-{self.run_tag}",
                "amount": 80.00,
                "coupon_code": coupon_code,
            },
        ).json()
        pay_b_id = pay_b_resp["payment"]["id"]
        assert pay_b_resp["payment"]["status"] == "confirmado"
        assert float(pay_b_resp["payment"]["amount"]) == 80.0
        tickets_b = pay_b_resp["tickets"]
        assert len(tickets_b) == 2, f"Expected 2 Zone B tickets, got {len(tickets_b)}"
        assert all(t["status"] == "emitido" for t in tickets_b)

        # Invalid voucher upload rejected (magic bytes guard) -> 400
        self.req(
            "POST",
            f"/api/payments/{pay_b_id}/voucher",
            expected=400,
            token=buyer_a_token,
            files={"file": ("fake.png", b"not-a-valid-image-binary", "image/png")},
        )

        # Valid PNG voucher upload -> 200
        pay_b_vouched = self.req(
            "POST",
            f"/api/payments/{pay_b_id}/voucher",
            expected=200,
            token=buyer_a_token,
            files={"file": ("voucher.png", VALID_PNG_BYTES, "image/png")},
        ).json()
        assert pay_b_vouched["voucher_url"] and pay_b_vouched["voucher_url"].startswith("/api/payments/media/")

        # Download PDF Receipt (%PDF-)
        receipt_pdf = self.req(
            "GET",
            f"/api/payments/{pay_b_id}/receipt/pdf",
            expected=200,
            token=buyer_a_token,
        )
        assert receipt_pdf.content.startswith(b"%PDF-"), "Receipt PDF missing %PDF- header"

        # Download QR PNG (\x89PNG) & Ticket PDF (%PDF-)
        ticket_b1 = tickets_b[0]
        qr_png = self.req(
            "GET",
            f"/api/tickets/{ticket_b1['id']}/qr",
            expected=200,
            token=buyer_a_token,
        )
        assert qr_png.content.startswith(b"\x89PNG\r\n\x1a\n"), "Ticket QR missing PNG magic bytes"

        ticket_pdf = self.req(
            "GET",
            f"/api/tickets/{ticket_b1['id']}/pdf",
            expected=200,
            token=buyer_a_token,
        )
        assert ticket_pdf.content.startswith(b"%PDF-"), "Ticket PDF missing %PDF- header"

        # Also pay Buyer A's Zone A order (2 x 100 = 200.00, Plin) for check-in & immutability tests
        pay_a_resp = self.req(
            "POST",
            "/api/payments",
            expected=201,
            token=buyer_a_token,
            json={
                "order_id": order_a_id,
                "payment_method": "plin",
                "operation_number": f"PLIN-{self.run_tag}",
                "amount": 200.00,
            },
        ).json()
        tickets_a = pay_a_resp["tickets"]
        assert len(tickets_a) == 2
        self.mark_pass(
            "Coupons, Payments, Vouchers, PDF Receipt & QR Ticket PDF",
            f"Coupon {coupon_code} (-20%), Yape S/80 + Plin S/200, PNG/PDF signatures verified",
        )

        # ------------------------------------------------------------------
        # 6. BR-07 (Part 2): Buyer Isolation, Validator Refund Deny & Remote Logout Revocation
        # ------------------------------------------------------------------
        self.req("GET", f"/api/tickets/orders/{order_a_id}", expected=(403, 404), token=buyer_b_token)
        self.req("GET", f"/api/tickets/{tickets_a[0]['id']}", expected=(403, 404), token=buyer_b_token)
        self.req("GET", f"/api/tickets/{tickets_a[0]['id']}/pdf", expected=(403, 404), token=buyer_b_token)
        self.req("GET", f"/api/payments/{pay_b_id}", expected=(403, 404), token=buyer_b_token)
        self.req(
            "POST",
            f"/api/payments/{pay_b_id}/refund",
            expected=403,
            token=val_token,
            json={"reason": "Intento no autorizado por validador"},
        )

        # Remote session revocation across microservices
        self.req("POST", "/api/auth/logout", expected=200, token=buyer_b_token)
        self.req("GET", "/api/auth/me", expected=401, token=buyer_b_token)
        self.req("GET", "/api/events", expected=401, token=buyer_b_token)
        self.req("GET", "/api/tickets/orders/my", expected=401, token=buyer_b_token)
        self.req("GET", "/api/payments", expected=401, token=buyer_b_token)
        self.mark_pass(
            "BR-07 (Buyer Isolation & Cross-Service Logout Revocation)",
            "Buyer B blocked on Buyer A resources (403); revoked JWT rejected (401) across all 4 services",
        )

        # ------------------------------------------------------------------
        # 7. BR-02: Single-Use QR Check-In & Live Attendance
        # ------------------------------------------------------------------
        # Nonexistent QR -> 404 INVALIDO
        invalid_scan = self.req(
            "POST",
            "/api/tickets/checkin",
            expected=404,
            token=val_token,
            json={"qr_code": f"TW-NONEXISTENT-{self.run_tag}", "event_id": event_id},
        ).json()
        assert invalid_scan["valid"] is False
        assert invalid_scan["reason_code"] == "INVALIDO"

        # First scan of Zone A Ticket #1 -> 200 VALIDO (< 2s)
        ticket_a1 = tickets_a[0]
        checkin_1 = self.req(
            "POST",
            "/api/tickets/checkin",
            expected=200,
            token=val_token,
            metric_name="POST /api/tickets/checkin",
            max_ms=2000.0,
            json={"qr_code": ticket_a1["qr_payload"], "event_id": event_id},
        ).json()
        assert checkin_1["valid"] is True
        assert checkin_1["decision"] == "VALIDO"
        assert checkin_1["reason_code"] == "INGRESO_REGISTRADO"
        assert checkin_1["ticket"]["status"] == "usado"

        # Second scan of same ticket -> 409 YA_USADO with first check-in timestamp
        checkin_2 = self.req(
            "POST",
            "/api/tickets/checkin",
            expected=409,
            token=val_token,
            json={"qr_code": ticket_a1["qr_payload"], "event_id": event_id},
        ).json()
        assert checkin_2["valid"] is False
        assert checkin_2["decision"] == "RECHAZADO"
        assert checkin_2["reason_code"] == "YA_USADO"
        assert checkin_2["first_checked_in_at"], "Missing first_checked_in_at on duplicate scan"

        # Live attendance panel
        attendance = self.req(
            "GET",
            f"/api/tickets/events/{event_id}/attendance",
            expected=200,
            token=val_token,
        ).json()
        assert attendance["sold_tickets"] == 4, f"Expected 4 sold tickets, got {attendance}"
        assert attendance["checked_in_tickets"] == 1, f"Expected 1 checked-in, got {attendance}"
        assert attendance["pending_checkin_tickets"] == 3
        self.mark_pass(
            "BR-02 (Single-Use QR Check-In & Live Attendance)",
            f"POST /api/tickets/checkin={self.timings_ms['POST /api/tickets/checkin']:.1f}ms, 2nd scan 409 YA_USADO ({checkin_2['first_checked_in_at']}), attendance 1/4",
        )

        # ------------------------------------------------------------------
        # 8. BR-05 & BR-03: Refund Financial Integrity & Refunded QR Rejected at Door
        # ------------------------------------------------------------------
        kpis_before = self.req(
            "GET",
            "/api/payments/dashboard/kpis",
            expected=200,
            token=admin_token,
        ).json()

        # Refund without valid reason -> 422
        self.req(
            "POST",
            f"/api/payments/{pay_b_id}/refund",
            expected=422,
            token=admin_token,
            json={"reason": ""},
        )

        # Refund Zone B payment with mandatory reason -> 200
        refund_res = self.req(
            "POST",
            f"/api/payments/{pay_b_id}/refund",
            expected=200,
            token=admin_token,
            json={"reason": "Solicitud del comprador por cambio de horario verificado"},
        ).json()
        assert refund_res["payment"]["status"] == "reembolsado"
        assert refund_res["capacity_released"] is True
        assert refund_res["invalidated_tickets_count"] == 2

        # Verify order & tickets became reembolsada / reembolsado
        order_b_after = self.req(
            "GET",
            f"/api/tickets/orders/{order_b_paid_id}",
            expected=200,
            token=buyer_a_token,
        ).json()
        assert order_b_after["status"] == "reembolsada"
        assert all(t["status"] == "reembolsado" for t in order_b_after["tickets"])

        # Verify Zone B capacity restored in events-service (available=3)
        ev_after_refund = self.req("GET", f"/api/events/public/{event_id}", expected=200).json()
        zb_after_refund = next(z for z in ev_after_refund["zones"] if z["id"] == zone_b_id)
        assert zb_after_refund["available_capacity"] == 3, (
            f"Expected Zone B available=3 after refund, got {zb_after_refund}"
        )

        # Verify dashboard KPIs exclude refunded S/ 80.00 from net revenue
        kpis_after = self.req(
            "GET",
            "/api/payments/dashboard/kpis",
            expected=200,
            token=admin_token,
        ).json()
        assert round(kpis_after["net_revenue_total"], 2) == round(
            kpis_before["net_revenue_total"] - 80.0, 2
        ), f"Net revenue mismatch: before={kpis_before['net_revenue_total']}, after={kpis_after['net_revenue_total']}"
        assert kpis_after["refunds_count"] == kpis_before["refunds_count"] + 1
        assert round(kpis_after["refunds_total_amount"], 2) == round(
            kpis_before["refunds_total_amount"] + 80.0, 2
        )
        assert kpis_after["tickets_sold"] == kpis_before["tickets_sold"] - 2

        # BR-03: Scanning refunded ticket at door -> 409 REEMBOLSADO
        refunded_scan = self.req(
            "POST",
            "/api/tickets/checkin",
            expected=409,
            token=val_token,
            json={"qr_code": ticket_b1["qr_payload"], "event_id": event_id},
        ).json()
        assert refunded_scan["valid"] is False
        assert refunded_scan["decision"] == "RECHAZADO"
        assert refunded_scan["reason_code"] == "REEMBOLSADO"
        self.mark_pass(
            "BR-05 & BR-03 (Refund Integrity & Refunded QR Rejected)",
            "Empty reason 422, refund 200, Zone B restored 3/3, net_revenue -S/80, door scan 409 REEMBOLSADO",
        )

        # ------------------------------------------------------------------
        # 9. BR-06: Price Immutability & Event Delete Protection
        # ------------------------------------------------------------------
        updated_zone_a = self.req(
            "PUT",
            f"/api/events/{event_id}/zones/{zone_a_id}",
            expected=200,
            token=org_token,
            json={"price": 150.00},
        ).json()
        assert float(updated_zone_a["price"]) == 150.0

        order_a_check = self.req(
            "GET",
            f"/api/tickets/orders/{order_a_id}",
            expected=200,
            token=buyer_a_token,
        ).json()
        assert float(order_a_check["unit_price"]) == 100.0, (
            f"Order A price mutated! Expected 100.0, got {order_a_check['unit_price']}"
        )
        assert float(order_a_check["total_amount"]) == 200.0

        # Cannot delete event with sold tickets -> 409 Conflict
        self.req("DELETE", f"/api/events/{event_id}", expected=409, token=org_token)
        self.mark_pass(
            "BR-06 (Price Immutability & Delete Protection)",
            "Zone A updated S/100->S/150 without mutating paid order; DELETE event blocked 409",
        )

        # ------------------------------------------------------------------
        # 10. Dashboard 6-Month Charts, Excel/PDF Reports, Settings & Audit Logs
        # ------------------------------------------------------------------
        charts = self.req(
            "GET",
            "/api/payments/dashboard/charts",
            expected=200,
            token=admin_token,
        ).json()
        assert len(charts["monthly_last_6_months"]) == 6, (
            f"Expected 6 monthly points, got {len(charts['monthly_last_6_months'])}"
        )

        sales_preview = self.req(
            "GET",
            f"/api/payments/reports/sales?report_type=sales&event_id={event_id}",
            expected=200,
            token=admin_token,
        ).json()
        assert len(sales_preview["rows"]) >= 1

        xlsx_sales = self.req(
            "GET",
            f"/api/payments/reports/export/excel?report_type=sales&event_id={event_id}",
            expected=200,
            token=admin_token,
        )
        assert xlsx_sales.content.startswith(b"PK"), "Sales Excel export missing PK zip signature"

        xlsx_att = self.req(
            "GET",
            f"/api/payments/reports/export/excel?report_type=attendance&event_id={event_id}",
            expected=200,
            token=admin_token,
        )
        assert xlsx_att.content.startswith(b"PK"), "Attendance Excel export missing PK zip signature"

        pdf_sales = self.req(
            "GET",
            f"/api/payments/reports/export/pdf?report_type=sales&event_id={event_id}",
            expected=200,
            token=admin_token,
        )
        assert pdf_sales.content.startswith(b"%PDF-"), "Sales PDF export missing %PDF- header"

        # Platform settings update & restore (keeps EKS demo state clean)
        orig_settings = self.req("GET", "/api/payments/settings", expected=200).json()
        updated_settings = self.req(
            "PUT",
            "/api/payments/settings",
            expected=200,
            token=admin_token,
            json={
                "business_name": f"TicketWave Perú SAC E2E {self.run_tag}",
                "ruc": orig_settings.get("ruc") or "20601234567",
                "phone": orig_settings.get("phone") or "999888777",
                "address": orig_settings.get("address") or "Av. Javier Prado Este 123, Lima",
                "support_email": orig_settings.get("support_email") or "soporte@ticketwave.pe",
            },
        ).json()
        assert self.run_tag in updated_settings["business_name"]
        # Restore original business name
        self.req(
            "PUT",
            "/api/payments/settings",
            expected=200,
            token=admin_token,
            json={
                "business_name": orig_settings["business_name"],
                "ruc": orig_settings.get("ruc"),
                "phone": orig_settings.get("phone"),
                "address": orig_settings.get("address"),
                "support_email": orig_settings.get("support_email"),
            },
        )

        # Cross-service audit logs persisted in auth-service
        audit_logs = self.req(
            "GET",
            "/api/auth/audit-logs?limit=200",
            expected=200,
            token=admin_token,
        ).json()
        logged_services = {entry["service_name"] for entry in audit_logs}
        for required_svc in (
            "auth-service",
            "events-service",
            "tickets-service",
            "payments-analytics-service",
        ):
            assert required_svc in logged_services, (
                f"Missing cross-service audit logs from '{required_svc}'. Found: {sorted(logged_services)}"
            )

        refund_audits = self.req(
            "GET",
            "/api/auth/audit-logs?action=PAYMENT_REFUNDED",
            expected=200,
            token=admin_token,
        ).json()
        assert len(refund_audits) >= 1, "Missing PAYMENT_REFUNDED audit entry in auth-service"

        self.mark_pass(
            "Dashboard 6m, Reports (.xlsx/.pdf), Settings & Cross-Service Audit Logs",
            f"6-month series OK, XLSX/PDF exports OK, settings persisted, audit services={sorted(logged_services)}",
        )

        print(
            f"=== E2E SMOKE SUITE: PASS ({len(self.passed_steps)}/10 checks, "
            f"timings_ms={self.timings_ms}) ==="
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="TicketWave Multi-Service E2E Acceptance Suite")
    parser.add_argument(
        "--base-url",
        default=os.getenv("E2E_BASE_URL", "http://127.0.0.1:8080"),
        help="Gateway or Ingress base URL (default: http://127.0.0.1:8080 or $E2E_BASE_URL)",
    )
    parser.add_argument(
        "--admin-email",
        default=os.getenv("E2E_ADMIN_EMAIL", "admin@ticketwave.pe"),
        help="Seeded admin email",
    )
    parser.add_argument(
        "--admin-password",
        default=os.getenv("E2E_ADMIN_PASSWORD", "TicketWave2026!"),
        help="Seeded admin password",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    runner = E2ERunner(
        base_url=args.base_url,
        admin_email=args.admin_email,
        admin_password=args.admin_password,
    )
    try:
        runner.run_all()
        return 0
    except Exception as exc:
        print(f"  [FAIL] E2E Smoke Suite failed: {exc}", file=sys.stderr)
        return 1
    finally:
        runner.close()


if __name__ == "__main__":
    raise SystemExit(main())
