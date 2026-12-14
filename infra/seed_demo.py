"""Idempotent TicketWave Peru Demo Data Seeder (Local Docker Compose & Live EKS).

Populates realistic Peruvian events, zones, organizers, validators, buyers,
promotional coupons, paid orders with QR tickets, door check-ins, 1 refunded
order, and commercial branding so the live TicketWave demo looks presentation-ready.

Usage:
    python infra/seed_demo.py --base-url http://127.0.0.1:8080
    python infra/seed_demo.py --base-url http://<eks-nlb-hostname> --admin-password <pwd>
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

LIMA_TZ = timezone(timedelta(hours=-5))


class DemoSeeder:
    """Seeds realistic Peruvian demo entities safely and idempotently via Gateway HTTP APIs."""

    def __init__(self, base_url: str, admin_email: str, admin_password: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.admin_email = admin_email
        self.admin_password = admin_password
        self.client = httpx.Client(base_url=self.base_url, timeout=30.0, follow_redirects=True)

    def close(self) -> None:
        self.client.close()

    def req(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        expected: int | tuple[int, ...] = 200,
        **kwargs: Any,
    ) -> httpx.Response:
        headers = dict(kwargs.pop("headers", {}) or {})
        if token:
            headers["Authorization"] = f"Bearer {token}"
        resp = self.client.request(method, path, headers=headers, **kwargs)
        ok_codes = (expected,) if isinstance(expected, int) else expected
        if resp.status_code not in ok_codes:
            raise RuntimeError(
                f"{method} {path} -> {resp.status_code} (expected {ok_codes}): {resp.text[:400]}"
            )
        return resp

    def login(self, email: str, password: str) -> str:
        data = self.req(
            "POST",
            "/api/auth/login",
            expected=200,
            json={"email": email, "password": password},
        ).json()
        return data["access_token"]

    def ensure_staff_user(
        self,
        admin_token: str,
        *,
        full_name: str,
        dni: str,
        phone: str,
        email: str,
        password: str,
        role: str,
    ) -> str:
        resp = self.client.post(
            "/api/auth/users",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "full_name": full_name,
                "dni": dni,
                "phone": phone,
                "email": email,
                "password": password,
                "role": role,
            },
        )
        if resp.status_code not in (201, 409):
            raise RuntimeError(f"Failed creating staff user {email}: {resp.status_code} {resp.text[:300]}")
        return self.login(email, password)

    def ensure_buyer_user(
        self,
        *,
        full_name: str,
        dni: str,
        phone: str,
        email: str,
        password: str,
    ) -> str:
        resp = self.client.post(
            "/api/auth/register",
            json={
                "full_name": full_name,
                "dni": dni,
                "phone": phone,
                "email": email,
                "password": password,
            },
        )
        if resp.status_code == 201:
            return resp.json()["access_token"]
        if resp.status_code == 409:
            return self.login(email, password)
        raise RuntimeError(f"Failed registering buyer {email}: {resp.status_code} {resp.text[:300]}")

    def ensure_event(self, token: str, existing_by_title: dict[str, dict], payload: dict) -> dict:
        if payload["title"] in existing_by_title:
            return existing_by_title[payload["title"]]
        ev = self.req("POST", "/api/events", token=token, expected=201, json=payload).json()
        if payload.get("publish", True) and ev["status"] != "publicado":
            ev = self.req(
                "PATCH",
                f"/api/events/{ev['id']}/status",
                token=token,
                expected=200,
                json={"status": "publicado"},
            ).json()
        existing_by_title[ev["title"]] = ev
        return ev

    def ensure_coupon(self, token: str, existing_codes: set[str], payload: dict) -> None:
        if payload["code"] in existing_codes:
            return
        resp = self.client.post(
            "/api/payments/coupons",
            headers={"Authorization": f"Bearer {token}"},
            json=payload,
        )
        if resp.status_code not in (201, 409):
            raise RuntimeError(f"Failed creating coupon {payload['code']}: {resp.status_code} {resp.text[:300]}")
        existing_codes.add(payload["code"])

    def run(self) -> None:
        print(f"=== TICKETWAVE PERU DEMO SEEDER (base_url={self.base_url}) ===")
        now = datetime.now(LIMA_TZ)

        # 1. Admin login & commercial branding (RF-31)
        admin_token = self.login(self.admin_email, self.admin_password)
        self.req(
            "PUT",
            "/api/payments/settings",
            token=admin_token,
            expected=200,
            json={
                "business_name": "TicketWave Perú Experiencias S.A.C.",
                "ruc": "20609874512",
                "phone": "987654321",
                "address": "Av. Pardo y Aliaga 640, San Isidro, Lima",
                "support_email": "hola@ticketwave.pe",
            },
        )
        print("  [OK] Configuración comercial actualizada (TicketWave Perú Experiencias S.A.C.)")

        # 2. Demo staff & buyers
        org_lima_token = self.ensure_staff_user(
            admin_token,
            full_name="Valeria Mendoza Ríos",
            dni="45812390",
            phone="984112233",
            email="organizadora@ticketwave.pe",
            password="DemoUser2026!",
            role="organizador",
        )
        org_cusco_token = self.ensure_staff_user(
            admin_token,
            full_name="Diego Quispe Huamán",
            dni="46923411",
            phone="984223344",
            email="productora.sur@ticketwave.pe",
            password="DemoUser2026!",
            role="organizador",
        )
        val_token = self.ensure_staff_user(
            admin_token,
            full_name="Carlos Paredes Vega",
            dni="47123456",
            phone="985334455",
            email="validador@ticketwave.pe",
            password="DemoUser2026!",
            role="validador",
        )
        buyer1_token = self.ensure_buyer_user(
            full_name="Camila Rojas Salazar",
            dni="72104589",
            phone="991234567",
            email="camila.rojas@demo.pe",
            password="DemoUser2026!",
        )
        buyer2_token = self.ensure_buyer_user(
            full_name="Mateo Fernández León",
            dni="73215690",
            phone="992345678",
            email="mateo.fernandez@demo.pe",
            password="DemoUser2026!",
        )
        buyer3_token = self.ensure_buyer_user(
            full_name="Lucía Chávez Torres",
            dni="74326701",
            phone="993456789",
            email="lucia.chavez@demo.pe",
            password="DemoUser2026!",
        )
        print("  [OK] Usuarios demo listos (2 organizadores, 1 validador, 3 compradores)")

        # 3. Realistic Peruvian Events (concierto, conferencia, teatro, deporte, feria)
        existing_events = self.req("GET", "/api/events", token=admin_token, expected=200).json()
        existing_by_title = {e["title"]: e for e in existing_events}

        events_catalog = [
            (
                org_lima_token,
                {
                    "title": "Vivo X El Rock 2026 — Edición Estadio Nacional",
                    "description": (
                        "El festival de rock alternativo e indie más grande del Perú regresa al Estadio Nacional "
                        "con 3 escenarios en simultáneo, bandas internacionales y leyendas del rock peruano."
                    ),
                    "category": "concierto",
                    "start_at": (now + timedelta(days=18)).replace(hour=15, minute=0, second=0, microsecond=0).isoformat(),
                    "end_at": (now + timedelta(days=18)).replace(hour=23, minute=30, second=0, microsecond=0).isoformat(),
                    "venue": "Estadio Nacional del Perú",
                    "address": "Calle José Díaz s/n, Cercado de Lima",
                    "city": "Lima",
                    "status": "publicado",
                    "zones": [
                        {"name": "Campo VIP Escenario Principal", "price": 280.00, "total_capacity": 120, "max_per_order": 4},
                        {"name": "Campo General", "price": 165.00, "total_capacity": 350, "max_per_order": 6},
                        {"name": "Tribuna Occidente Numerada", "price": 120.00, "total_capacity": 200, "max_per_order": 6},
                    ],
                },
            ),
            (
                org_lima_token,
                {
                    "title": "Cloud & Kubernetes Summit Lima 2026",
                    "description": (
                        "Conferencia técnica presencial sobre arquitectura cloud-native, microservicios, Amazon EKS, "
                        "observabilidad y DevSecOps con speakers de LATAM y talleres prácticos."
                    ),
                    "category": "conferencia",
                    "start_at": (now + timedelta(days=12)).replace(hour=9, minute=0, second=0, microsecond=0).isoformat(),
                    "end_at": (now + timedelta(days=12)).replace(hour=18, minute=30, second=0, microsecond=0).isoformat(),
                    "venue": "Centro de Convenciones de Lima",
                    "address": "Av. de la Arqueología 206, San Borja",
                    "city": "Lima",
                    "status": "publicado",
                    "zones": [
                        {"name": "Pase Full Access + Workshops", "price": 190.00, "total_capacity": 80, "max_per_order": 3},
                        {"name": "Pase Conferencia General", "price": 95.00, "total_capacity": 250, "max_per_order": 5},
                        {"name": "Pase Estudiante Universitario", "price": 45.00, "total_capacity": 100, "max_per_order": 2},
                    ],
                },
            ),
            (
                org_cusco_token,
                {
                    "title": "Gala Sinfónica Andina — Gran Teatro Nacional",
                    "description": (
                        "Ensamble sinfónico de 60 músicos fusionando obras clásicas con instrumentos tradicionales "
                        "del Cusco y Arequipa en una noche inolvidable."
                    ),
                    "category": "teatro",
                    "start_at": (now + timedelta(days=25)).replace(hour=20, minute=0, second=0, microsecond=0).isoformat(),
                    "end_at": (now + timedelta(days=25)).replace(hour=22, minute=30, second=0, microsecond=0).isoformat(),
                    "venue": "Gran Teatro Nacional",
                    "address": "Av. Javier Prado Este 2225, San Borja",
                    "city": "Lima",
                    "status": "publicado",
                    "zones": [
                        {"name": "Platea Preferencial", "price": 150.00, "total_capacity": 90, "max_per_order": 4},
                        {"name": "Mezzanine Piso 2", "price": 90.00, "total_capacity": 140, "max_per_order": 4},
                        {"name": "Galería Superior", "price": 55.00, "total_capacity": 120, "max_per_order": 6},
                    ],
                },
            ),
            (
                org_cusco_token,
                {
                    "title": "Clásico Nocturno — Copa Ciudad Blanca Arequipa",
                    "description": (
                        "Partido amistoso internacional bajo luces en el Estadio Monumental de la UNSA con fan fest "
                        "gastronómico y show de medio tiempo."
                    ),
                    "category": "deporte",
                    "start_at": (now + timedelta(days=32)).replace(hour=19, minute=30, second=0, microsecond=0).isoformat(),
                    "end_at": (now + timedelta(days=32)).replace(hour=22, minute=0, second=0, microsecond=0).isoformat(),
                    "venue": "Estadio Monumental de la UNSA",
                    "address": "Av. Venezuela s/n, Cercado",
                    "city": "Arequipa",
                    "status": "publicado",
                    "zones": [
                        {"name": "Palco VIP", "price": 130.00, "total_capacity": 60, "max_per_order": 4},
                        {"name": "Tribuna Oriente", "price": 65.00, "total_capacity": 300, "max_per_order": 6},
                        {"name": "Tribuna Popular Norte", "price": 35.00, "total_capacity": 400, "max_per_order": 6},
                    ],
                },
            ),
            (
                org_lima_token,
                {
                    "title": "Feria Gastronómica Sabores del Pacífico — Costa Verde",
                    "description": (
                        "Más de 40 restaurantes peruanos, barra marina, cocina en vivo con chefs invitados y zona "
                        "familiar frente al mar en Magdalena del Mar."
                    ),
                    "category": "feria",
                    "start_at": (now + timedelta(days=40)).replace(hour=11, minute=0, second=0, microsecond=0).isoformat(),
                    "end_at": (now + timedelta(days=40)).replace(hour=21, minute=0, second=0, microsecond=0).isoformat(),
                    "venue": "Explanada Costa Verde Magdalena",
                    "address": "Circuito de Playas Costa Verde, Magdalena del Mar",
                    "city": "Lima",
                    "status": "publicado",
                    "zones": [
                        {"name": "Ingreso + Degustación Premium", "price": 85.00, "total_capacity": 150, "max_per_order": 5},
                        {"name": "Entrada General Día Completo", "price": 30.00, "total_capacity": 500, "max_per_order": 6},
                    ],
                },
            ),
        ]

        seeded_events: list[dict] = []
        for owner_token, ev_payload in events_catalog:
            ev = self.ensure_event(owner_token, existing_by_title, ev_payload)
            seeded_events.append(ev)
        print(f"  [OK] {len(seeded_events)} eventos peruanos publicados con zonas de precio en S/")

        # 4. Promotional coupons (RF-27)
        existing_coupons = {
            c["code"] for c in self.req("GET", "/api/payments/coupons", token=admin_token, expected=200).json()
        }
        self.ensure_coupon(
            admin_token,
            existing_coupons,
            {
                "code": "BIENVENIDO15",
                "discount_type": "percentage",
                "discount_value": 15,
                "valid_from": (now - timedelta(days=1)).isoformat(),
                "valid_until": (now + timedelta(days=60)).isoformat(),
                "max_uses": 200,
                "event_id": None,
                "is_active": True,
            },
        )
        self.ensure_coupon(
            admin_token,
            existing_coupons,
            {
                "code": "CLOUDLIMA25",
                "discount_type": "fixed",
                "discount_value": 25.00,
                "valid_from": (now - timedelta(days=1)).isoformat(),
                "valid_until": (now + timedelta(days=30)).isoformat(),
                "max_uses": 50,
                "event_id": seeded_events[1]["id"],
                "is_active": True,
            },
        )
        print("  [OK] Cupones promocionales activos: BIENVENIDO15 (-15%), CLOUDLIMA25 (-S/ 25.00)")

        # 5. Seed paid orders, QR tickets, check-ins, and 1 refunded order (only if buyer1 has no orders yet)
        existing_buyer1_orders = self.req("GET", "/api/tickets/orders/my", token=buyer1_token, expected=200).json()
        if len(existing_buyer1_orders) == 0:
            rock_ev = seeded_events[0]
            cloud_ev = seeded_events[1]
            teatro_ev = seeded_events[2]

            # Order 1: Camila buys 2 VIP tickets for Vivo X El Rock with BIENVENIDO15 via Yape + 1 check-in
            o1 = self.req(
                "POST",
                "/api/tickets/orders",
                token=buyer1_token,
                expected=201,
                json={
                    "event_id": rock_ev["id"],
                    "zone_id": rock_ev["zones"][0]["id"],
                    "quantity": 2,
                    "attendee_name": "Camila Rojas Salazar",
                    "attendee_dni": "72104589",
                    "coupon_code": "BIENVENIDO15",
                },
            ).json()
            p1 = self.req(
                "POST",
                "/api/payments",
                token=buyer1_token,
                expected=201,
                json={
                    "order_id": o1["id"],
                    "payment_method": "yape",
                    "operation_number": "YAPE-DEMO-901245",
                    "amount": float(o1["total_amount"]),
                    "coupon_code": "BIENVENIDO15",
                },
            ).json()
            # Check-in first ticket at door
            self.req(
                "POST",
                "/api/tickets/checkin",
                token=val_token,
                expected=200,
                json={"qr_code": p1["tickets"][0]["qr_payload"], "event_id": rock_ev["id"]},
            )

            # Order 2: Mateo buys 2 Cloud Summit Full Access tickets with CLOUDLIMA25 via Plin + 2 check-ins
            o2 = self.req(
                "POST",
                "/api/tickets/orders",
                token=buyer2_token,
                expected=201,
                json={
                    "event_id": cloud_ev["id"],
                    "zone_id": cloud_ev["zones"][0]["id"],
                    "quantity": 2,
                    "attendee_name": "Mateo Fernández León",
                    "attendee_dni": "73215690",
                    "coupon_code": "CLOUDLIMA25",
                },
            ).json()
            p2 = self.req(
                "POST",
                "/api/payments",
                token=buyer2_token,
                expected=201,
                json={
                    "order_id": o2["id"],
                    "payment_method": "plin",
                    "operation_number": "PLIN-DEMO-448821",
                    "amount": float(o2["total_amount"]),
                    "coupon_code": "CLOUDLIMA25",
                },
            ).json()
            for ticket in p2["tickets"]:
                self.req(
                    "POST",
                    "/api/tickets/checkin",
                    token=val_token,
                    expected=200,
                    json={"qr_code": ticket["qr_payload"], "event_id": cloud_ev["id"]},
                )

            # Order 3: Lucia buys 3 Gala Sinfonica tickets via transferencia
            o3 = self.req(
                "POST",
                "/api/tickets/orders",
                token=buyer3_token,
                expected=201,
                json={
                    "event_id": teatro_ev["id"],
                    "zone_id": teatro_ev["zones"][1]["id"],
                    "quantity": 3,
                    "attendee_name": "Lucía Chávez Torres",
                    "attendee_dni": "74326701",
                },
            ).json()
            self.req(
                "POST",
                "/api/payments",
                token=buyer3_token,
                expected=201,
                json={
                    "order_id": o3["id"],
                    "payment_method": "transferencia",
                    "operation_number": "BCP-DEMO-774512",
                    "amount": float(o3["total_amount"]),
                },
            )

            # Order 4: Camila buys 1 Rock General ticket via tarjeta, then Admin refunds it (demo BR-05)
            o4 = self.req(
                "POST",
                "/api/tickets/orders",
                token=buyer1_token,
                expected=201,
                json={
                    "event_id": rock_ev["id"],
                    "zone_id": rock_ev["zones"][1]["id"],
                    "quantity": 1,
                    "attendee_name": "Camila Rojas Salazar",
                    "attendee_dni": "72104589",
                },
            ).json()
            p4 = self.req(
                "POST",
                "/api/payments",
                token=buyer1_token,
                expected=201,
                json={
                    "order_id": o4["id"],
                    "payment_method": "tarjeta",
                    "operation_number": "CARD-DEMO-330198",
                    "amount": float(o4["total_amount"]),
                },
            ).json()
            self.req(
                "POST",
                f"/api/payments/{p4['payment']['id']}/refund",
                token=admin_token,
                expected=200,
                json={"reason": "Cambio de fecha laboral solicitado por la compradora (demo reembolso)"},
            )
            print("  [OK] 4 órdenes demo creadas (3 pagadas con QR + 3 check-ins + 1 reembolsada)")
        else:
            print("  [SKIP] Órdenes demo ya existían (idempotencia preservada)")

        print("=== DEMO SEED COMPLETE ===")
        print("  Cuentas demo listas (password: DemoUser2026!):")
        print("    - Organizador: organizadora@ticketwave.pe")
        print("    - Validador:   validador@ticketwave.pe")
        print("    - Comprador:   camila.rojas@demo.pe")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed realistic Peruvian demo data into TicketWave")
    parser.add_argument(
        "--base-url",
        default=os.getenv("E2E_BASE_URL", "http://127.0.0.1:8080"),
        help="Gateway or EKS Ingress base URL",
    )
    parser.add_argument("--admin-email", default=os.getenv("E2E_ADMIN_EMAIL", "admin@ticketwave.pe"))
    parser.add_argument("--admin-password", default=os.getenv("E2E_ADMIN_PASSWORD", "TicketWave2026!"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    seeder = DemoSeeder(args.base_url, args.admin_email, args.admin_password)
    try:
        seeder.run()
        return 0
    except Exception as exc:
        print(f"  [FAIL] Demo seeder failed: {exc}", file=sys.stderr)
        return 1
    finally:
        seeder.close()


if __name__ == "__main__":
    raise SystemExit(main())
