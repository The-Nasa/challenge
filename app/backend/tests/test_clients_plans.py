from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient

from app.utils.time_utils import today_lima


# ---------------------------------------------------------------------------
# TC-CLI-01 & TC-CLI-05: Creación de clientes y validaciones DNI / celular / unicidad
# ---------------------------------------------------------------------------


def test_create_client_full_fields_and_validations(
    client: TestClient,
    admin_headers: dict[str, str],
):
    # TC-CLI-01: Crear cliente con todos los campos
    resp = client.post(
        "/api/v1/clients",
        headers=admin_headers,
        json={
            "full_name": "Juan Carlos Pérez",
            "dni": "45678912",
            "phone": "987654321",
            "address": "Av. Pardo 550",
            "reference": "Edificio azul, piso 3",
            "zone": "Miraflores",
            "route_order": 2,
            "email": "juan.perez@ejemplo.com",
            "notes": "Sin ají, alérgico al maní",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["full_name"] == "Juan Carlos Pérez"
    assert data["dni"] == "45678912"
    assert data["phone"] == "987654321"
    assert data["notes"] == "Sin ají, alérgico al maní"
    assert data["is_active"] is True
    assert data["credit_balance"] == 0.0

    # Cliente con correo opcional vacío -> aceptado como None
    resp_no_email = client.post(
        "/api/v1/clients",
        headers=admin_headers,
        json={
            "full_name": "Rosa Gómez",
            "dni": "45678913",
            "phone": "987654322",
            "address": "Jr. Unión 100",
            "email": "",
        },
    )
    assert resp_no_email.status_code == 201
    assert resp_no_email.json()["email"] is None

    # TC-CLI-05: Validación DNI != 8 dígitos o no numérico -> 422
    for bad_dni in ("1234567", "123456789", "1234567A", ""):
        r = client.post(
            "/api/v1/clients",
            headers=admin_headers,
            json={
                "full_name": "Test Bad DNI",
                "dni": bad_dni,
                "phone": "911223344",
                "address": "Av. Test 123",
            },
        )
        assert r.status_code == 422, f"Expected 422 for dni={bad_dni!r}, got {r.status_code}"

    # Validación celular != 9 dígitos o no numérico -> 422
    for bad_phone in ("98765432", "9876543210", "98765432A", ""):
        r = client.post(
            "/api/v1/clients",
            headers=admin_headers,
            json={
                "full_name": "Test Bad Phone",
                "dni": "22334455",
                "phone": bad_phone,
                "address": "Av. Test 123",
            },
        )
        assert r.status_code == 422, f"Expected 422 for phone={bad_phone!r}, got {r.status_code}"

    # Unicidad DNI -> 409 Conflict
    r_dup_dni = client.post(
        "/api/v1/clients",
        headers=admin_headers,
        json={
            "full_name": "Duplicado DNI",
            "dni": "45678912",
            "phone": "900112233",
            "address": "Av. Otra 100",
        },
    )
    assert r_dup_dni.status_code == 409
    assert r_dup_dni.json().get("code") == "DUPLICATE_DNI"

    # Unicidad celular -> 409 Conflict
    r_dup_phone = client.post(
        "/api/v1/clients",
        headers=admin_headers,
        json={
            "full_name": "Duplicado Celular",
            "dni": "88776655",
            "phone": "987654321",
            "address": "Av. Otra 100",
        },
    )
    assert r_dup_phone.status_code == 409
    assert r_dup_phone.json().get("code") == "DUPLICATE_PHONE"


# ---------------------------------------------------------------------------
# TC-CLI-02 & TC-CLI-04: Edición, soft-delete preservando historial y ficha completa
# ---------------------------------------------------------------------------


def test_edit_soft_delete_and_client_detail_ficha(
    client: TestClient,
    admin_headers: dict[str, str],
    make_client,
    make_plan,
    make_subscription,
    make_payment,
):
    today = today_lima()
    monday = today - timedelta(days=today.weekday())

    cli = make_client(full_name="María Elena Quispe", dni="70123456", phone="970123456")
    plan = make_plan(name="Plan Ficha Mensual", price=240.00, duration_type="mensual", service_days="lunes_a_viernes")
    sub = make_subscription(cli["id"], plan["id"], monday)
    make_payment(cli["id"], amount=100.00, method="yape", subscription_id=sub["id"], payment_date=today)

    # Editar dirección y observaciones (RF-08)
    resp_edit = client.put(
        f"/api/v1/clients/{cli['id']}",
        headers=admin_headers,
        json={
            "address": "Calle Las Begonias 400",
            "notes": "Sin gluten, entregar en recepción",
            "zone": "San Isidro",
        },
    )
    assert resp_edit.status_code == 200
    assert resp_edit.json()["address"] == "Calle Las Begonias 400"
    assert resp_edit.json()["notes"] == "Sin gluten, entregar en recepción"
    assert resp_edit.json()["zone"] == "San Isidro"

    # Ficha completa antes de desactivar (RF-10)
    resp_ficha = client.get(f"/api/v1/clients/{cli['id']}", headers=admin_headers)
    assert resp_ficha.status_code == 200
    ficha = resp_ficha.json()
    assert ficha["current_subscription"]["id"] == sub["id"]
    assert len(ficha["subscriptions"]) == 1
    assert len(ficha["payments"]) == 1
    assert "deliveries" in ficha
    assert ficha["total_pending_debt"] == 140.0
    assert ficha["credit_balance"] == 0.0
    assert ficha["whatsapp_collection_url"] is not None
    assert ficha["whatsapp_collection_url"].startswith("https://wa.me/51970123456?text=")

    # Desactivar cliente (soft-delete, RF-08) -> historial intacto y ficha aún accesible
    resp_deact = client.patch(
        f"/api/v1/clients/{cli['id']}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert resp_deact.status_code == 200
    assert resp_deact.json()["is_active"] is False
    assert resp_deact.json()["derived_status"] == "inactivo"

    resp_ficha_after = client.get(f"/api/v1/clients/{cli['id']}", headers=admin_headers)
    assert resp_ficha_after.status_code == 200
    ficha_after = resp_ficha_after.json()
    assert ficha_after["is_active"] is False
    assert len(ficha_after["subscriptions"]) == 1
    assert len(ficha_after["payments"]) == 1


# ---------------------------------------------------------------------------
# TC-CLI-03: Búsqueda por nombre/DNI/celular y filtros activo/suspendido/moroso/inactivo
# ---------------------------------------------------------------------------


def test_search_and_filter_clients_by_status(
    client: TestClient,
    admin_headers: dict[str, str],
    make_client,
    make_plan,
    make_subscription,
    make_payment,
):
    today = today_lima()
    monday = today - timedelta(days=today.weekday())
    plan = make_plan(name="Plan Filtro", price=200.00, duration_type="mensual", service_days="lunes_a_viernes")

    # 1. Cliente ACTIVO (al día)
    c_active = make_client(full_name="Carlos Activo", dni="11111111", phone="911111111", zone="Surco")
    s_active = make_subscription(c_active["id"], plan["id"], monday)
    make_payment(c_active["id"], amount=200.00, method="yape", subscription_id=s_active["id"], payment_date=today)

    # 2. Cliente SUSPENDIDO (pagado y suspendido cubriendo hoy)
    c_susp = make_client(full_name="Sofía Suspendida", dni="22222222", phone="922222222", zone="Miraflores")
    s_susp = make_subscription(c_susp["id"], plan["id"], monday)
    make_payment(c_susp["id"], amount=200.00, method="plin", subscription_id=s_susp["id"], payment_date=today)
    resp_susp = client.post(
        f"/api/v1/subscriptions/{s_susp['id']}/suspend",
        headers=admin_headers,
        json={
            "start_date": monday.isoformat(),
            "end_date": (monday + timedelta(days=6)).isoformat(),
            "reason": "Viaje de trabajo",
        },
    )
    assert resp_susp.status_code == 200

    # 3. Cliente MOROSO (deuda pendiente)
    c_moroso = make_client(full_name="Marco Moroso", dni="33333333", phone="933333333", zone="Surco")
    make_subscription(c_moroso["id"], plan["id"], monday)

    # 4. Cliente INACTIVO
    c_inact = make_client(full_name="Inés Inactiva", dni="44444444", phone="944444444", zone="Lince")
    client.patch(f"/api/v1/clients/{c_inact['id']}/status", headers=admin_headers, json={"is_active": False})

    # Búsqueda por nombre, DNI y celular (RF-09)
    r_name = client.get("/api/v1/clients", headers=admin_headers, params={"search": "sofía"})
    assert [x["id"] for x in r_name.json()] == [c_susp["id"]]

    r_dni = client.get("/api/v1/clients", headers=admin_headers, params={"search": "33333333"})
    assert [x["id"] for x in r_dni.json()] == [c_moroso["id"]]

    r_phone = client.get("/api/v1/clients", headers=admin_headers, params={"search": "911111111"})
    assert [x["id"] for x in r_phone.json()] == [c_active["id"]]

    # Filtros por estado
    assert [x["id"] for x in client.get("/api/v1/clients", headers=admin_headers, params={"status": "activo"}).json()] == [c_active["id"]]
    assert [x["id"] for x in client.get("/api/v1/clients", headers=admin_headers, params={"status": "suspendido"}).json()] == [c_susp["id"]]
    assert [x["id"] for x in client.get("/api/v1/clients", headers=admin_headers, params={"status": "moroso"}).json()] == [c_moroso["id"]]
    assert [x["id"] for x in client.get("/api/v1/clients", headers=admin_headers, params={"status": "inactivo"}).json()] == [c_inact["id"]]


# ---------------------------------------------------------------------------
# TC-PLN-01, TC-PLN-02, TC-PLN-03: Planes, días de servicio, precio snapshot, desactivación
# ---------------------------------------------------------------------------


def test_plans_creation_service_days_price_edit_and_deactivation(
    client: TestClient,
    admin_headers: dict[str, str],
    make_client,
    make_subscription,
):
    # TC-PLN-01: Validar las 6 combinaciones duración x días de servicio
    combos = [
        ("semanal", "lunes_a_viernes", 5),
        ("semanal", "lunes_a_sabado", 6),
        ("quincenal", "lunes_a_viernes", 10),
        ("quincenal", "lunes_a_sabado", 12),
        ("mensual", "lunes_a_viernes", 20),
        ("mensual", "lunes_a_sabado", 24),
    ]
    created_plans = []
    for idx, (dur, sdays, expected_days) in enumerate(combos, start=1):
        resp = client.post(
            "/api/v1/plans",
            headers=admin_headers,
            json={
                "name": f"Plan {dur} {sdays} #{idx}",
                "description": "Comida casera",
                "price": 100.00 * idx,
                "duration_type": dur,
                "service_days": sdays,
                "included_meals": "Almuerzo completo",
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["total_service_days"] == expected_days
        created_plans.append(body)

    # Nombre duplicado -> 409; precio <= 0 -> 422
    assert (
        client.post(
            "/api/v1/plans",
            headers=admin_headers,
            json={
                "name": created_plans[0]["name"],
                "price": 50.00,
                "duration_type": "semanal",
                "service_days": "lunes_a_viernes",
                "included_meals": "Almuerzo",
            },
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/plans",
            headers=admin_headers,
            json={
                "name": "Plan Gratis Invalido",
                "price": 0,
                "duration_type": "semanal",
                "service_days": "lunes_a_viernes",
                "included_meals": "Almuerzo",
            },
        ).status_code
        == 422
    )

    # TC-PLN-02 (RF-14): Editar precio del plan NO afecta suscripciones ya creadas
    target_plan = created_plans[4]  # mensual L-V, price=500.00
    cli = make_client()
    today = today_lima()
    sub = make_subscription(cli["id"], target_plan["id"], today)
    assert sub["agreed_price"] == 500.0
    assert sub["pending_balance"] == 500.0

    resp_upd = client.put(
        f"/api/v1/plans/{target_plan['id']}",
        headers=admin_headers,
        json={"price": 620.00},
    )
    assert resp_upd.status_code == 200
    assert resp_upd.json()["price"] == 620.0

    sub_after = client.get(f"/api/v1/subscriptions/{sub['id']}", headers=admin_headers).json()
    assert sub_after["agreed_price"] == 500.0
    assert sub_after["pending_balance"] == 500.0

    # TC-PLN-03 (RF-15): Desactivar plan impide asignarlo a nuevos clientes
    plan_to_disable = created_plans[0]
    resp_off = client.patch(
        f"/api/v1/plans/{plan_to_disable['id']}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert resp_off.status_code == 200
    assert resp_off.json()["is_active"] is False

    # active_only=true lo excluye
    active_ids = [p["id"] for p in client.get("/api/v1/plans", headers=admin_headers, params={"active_only": True}).json()]
    assert plan_to_disable["id"] not in active_ids

    cli2 = make_client()
    resp_assign_disabled = client.post(
        "/api/v1/subscriptions",
        headers=admin_headers,
        json={"client_id": cli2["id"], "plan_id": plan_to_disable["id"], "start_date": today.isoformat()},
    )
    assert resp_assign_disabled.status_code == 400
    assert resp_assign_disabled.json().get("code") == "PLAN_INACTIVE"
