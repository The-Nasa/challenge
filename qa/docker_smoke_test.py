from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import date, timedelta

import httpx

CONTAINER_NAME = "pension-qa-smoke"
IMAGE_NAME = "pension-qa:test"
PORT = 18000
BASE_URL = f"http://127.0.0.1:{PORT}"
ADMIN_EMAIL = "admin@pension.local"
ADMIN_PASS = "QaDockerPass2026!"
JWT_SECRET = "qa_smoke_test_secret_key_minimum_32_characters_long_987654321"


def run_cmd(args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, check=check)


def main() -> int:
    # Limpiar cualquier contenedor previo con el mismo nombre
    run_cmd(["docker", "rm", "-f", CONTAINER_NAME], check=False)

    print(f"[1/4] Starting container {CONTAINER_NAME} from {IMAGE_NAME} on port {PORT}...")
    run_cmd(
        [
            "docker",
            "run",
            "-d",
            "--name",
            CONTAINER_NAME,
            "-p",
            f"{PORT}:8000",
            "-e",
            f"JWT_SECRET_KEY={JWT_SECRET}",
            "-e",
            f"SEED_ADMIN_EMAIL={ADMIN_EMAIL}",
            "-e",
            f"SEED_ADMIN_PASSWORD={ADMIN_PASS}",
            IMAGE_NAME,
        ]
    )

    try:
        client = httpx.Client(base_url=BASE_URL, timeout=10.0)

        # Esperar a que /health responda 200 OK
        print("[2/4] Waiting for GET /health -> 200 OK...")
        health_ok = False
        health_ms = 0.0
        health_body = None
        for attempt in range(30):
            try:
                t0 = time.perf_counter()
                r = client.get("/health")
                health_ms = (time.perf_counter() - t0) * 1000.0
                if r.status_code == 200:
                    health_body = r.json()
                    assert health_body["status"] == "ok"
                    assert health_body["database"] == "connected"
                    assert health_body["timezone"] == "America/Lima"
                    health_ok = True
                    break
            except Exception:
                pass
            time.sleep(0.5)

        if not health_ok:
            logs = run_cmd(["docker", "logs", CONTAINER_NAME], check=False)
            print("CONTAINER LOGS:\n", logs.stdout, logs.stderr)
            raise RuntimeError("Container failed to become healthy on /health")

        print(f"  OK /health ({health_ms:.1f} ms): {json.dumps(health_body)}")
        assert health_ms < 3000.0

        # Verificar SPA root (/) y /menu-hoy y API pública sin auth
        print("[3/4] Verifying Frontend SPA (/, /menu-hoy) and Public API...")
        t0 = time.perf_counter()
        r_root = client.get("/")
        root_ms = (time.perf_counter() - t0) * 1000.0
        assert r_root.status_code == 200, f"GET / returned {r_root.status_code}"
        assert "text/html" in r_root.headers.get("content-type", "")
        assert '<div id="root">' in r_root.text
        assert 'name="viewport"' in r_root.text
        assert root_ms < 3000.0
        print(f"  OK GET / ({root_ms:.1f} ms, {len(r_root.content)} bytes HTML)")

        r_menu_spa = client.get("/menu-hoy")
        assert r_menu_spa.status_code == 200
        assert '<div id="root">' in r_menu_spa.text
        print(f"  OK GET /menu-hoy (200 HTML)")

        r_pub_menu = client.get("/api/v1/public/menu/today")
        assert r_pub_menu.status_code == 200
        print(f"  OK GET /api/v1/public/menu/today (200 JSON, no auth)")

        # Flujo E2E completo contra contenedor en vivo
        print("[4/4] Running live HTTP E2E flow...")
        r_login = client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASS})
        assert r_login.status_code == 200, f"Login failed: {r_login.text}"
        token = r_login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("  OK POST /api/v1/auth/login (200)")

        r_plan = client.post(
            "/api/v1/plans",
            headers=headers,
            json={
                "name": "Mensual Ejecutivo E2E",
                "description": "Almuerzo completo",
                "price": 240.00,
                "duration_type": "mensual",
                "service_days": "lunes_a_viernes",
                "included_meals": "Solo almuerzo",
            },
        )
        assert r_plan.status_code == 201, f"Create plan failed: {r_plan.text}"
        plan = r_plan.json()
        print(f"  OK POST /api/v1/plans -> id={plan['id']}, days={plan['total_service_days']}")

        r_cli = client.post(
            "/api/v1/clients",
            headers=headers,
            json={
                "full_name": "Pedro Castillo E2E",
                "dni": "44556677",
                "phone": "944556677",
                "address": "Av. Javier Prado 1200",
                "zone": "San Isidro",
                "route_order": 1,
                "notes": "Sin ají",
            },
        )
        assert r_cli.status_code == 201, f"Create client failed: {r_cli.text}"
        cli = r_cli.json()
        print(f"  OK POST /api/v1/clients -> id={cli['id']}")

        today = date.today()
        monday = today - timedelta(days=today.weekday())
        wednesday = monday + timedelta(days=2)

        r_sub = client.post(
            "/api/v1/subscriptions",
            headers=headers,
            json={"client_id": cli["id"], "plan_id": plan["id"], "start_date": monday.isoformat()},
        )
        assert r_sub.status_code == 201, f"Create subscription failed: {r_sub.text}"
        sub = r_sub.json()
        assert sub["status"] == "pendiente_pago"
        print(f"  OK POST /api/v1/subscriptions -> id={sub['id']}, end_date={sub['end_date']}")

        r_pay = client.post(
            "/api/v1/payments",
            headers=headers,
            json={
                "client_id": cli["id"],
                "subscription_id": sub["id"],
                "amount": 240.00,
                "method": "yape",
                "operation_number": "E2E-YAPE-001",
            },
        )
        assert r_pay.status_code == 201, f"Register payment failed: {r_pay.text}"
        pay = r_pay.json()
        assert pay["subscription_status"] in ("activa", "por_vencer")
        assert pay["subscription_pending_balance"] == 0.0
        pay_id = pay["payment"]["id"]
        print(f"  OK POST /api/v1/payments -> receipt={pay['payment']['receipt_number']}, status={pay['subscription_status']}")

        r_pdf = client.get(f"/api/v1/payments/{pay_id}/receipt", headers=headers)
        assert r_pdf.status_code == 200
        assert r_pdf.headers["content-type"] == "application/pdf"
        assert r_pdf.content.startswith(b"%PDF")
        print(f"  OK GET /api/v1/payments/{pay_id}/receipt -> PDF ({len(r_pdf.content)} bytes)")

        t0 = time.perf_counter()
        r_del = client.get("/api/v1/deliveries/daily", headers=headers, params={"date": wednesday.isoformat()})
        del_ms = (time.perf_counter() - t0) * 1000.0
        assert r_del.status_code == 200
        del_items = r_del.json()["items"]
        assert any(i["client_id"] == cli["id"] for i in del_items)
        assert del_ms < 3000.0
        print(f"  OK GET /api/v1/deliveries/daily?date={wednesday} ({del_ms:.1f} ms) -> {len(del_items)} eligible")

        t0 = time.perf_counter()
        r_dash = client.get("/api/v1/dashboard", headers=headers)
        dash_ms = (time.perf_counter() - t0) * 1000.0
        assert r_dash.status_code == 200
        dash = r_dash.json()
        assert dash["monthly_income"] == 240.0
        assert dash["active_clients_count"] == 1
        assert len(dash["income_last_6_months"]) == 6
        assert dash_ms < 3000.0
        print(f"  OK GET /api/v1/dashboard ({dash_ms:.1f} ms) -> monthly_income={dash['monthly_income']}, active={dash['active_clients_count']}")

        r_xlsx = client.get("/api/v1/reports/payments", headers=headers, params={"export": "xlsx"})
        assert r_xlsx.status_code == 200 and r_xlsx.content.startswith(b"PK")
        print(f"  OK GET /api/v1/reports/payments?export=xlsx -> XLSX ({len(r_xlsx.content)} bytes)")

        r_bkp = client.post("/api/v1/backups/run", headers=headers)
        assert r_bkp.status_code == 201 and r_bkp.json()["filename"].endswith(".db")
        print(f"  OK POST /api/v1/backups/run -> {r_bkp.json()['filename']} ({r_bkp.json()['size_bytes']} bytes)")

        client.close()
        print("\nDOCKER SMOKE & E2E TEST: 100% PASSED")
        return 0
    finally:
        print(f"Cleaning up container {CONTAINER_NAME}...")
        run_cmd(["docker", "rm", "-f", CONTAINER_NAME], check=False)


if __name__ == "__main__":
    sys.exit(main())
