from __future__ import annotations

from datetime import date, timedelta
from io import BytesIO
from urllib.parse import unquote

import openpyxl
from fastapi.testclient import TestClient

from app.utils.time_utils import add_service_days, calculate_end_date, today_lima, week_monday


# ---------------------------------------------------------------------------
# TC-MNU-01..04: Menú diario, semanal, copiar semana anterior y vista pública
# ---------------------------------------------------------------------------


def test_menus_daily_weekly_copy_and_public_share(
    client: TestClient,
    admin_headers: dict[str, str],
):
    today = today_lima()
    mon = week_monday(today)
    next_mon = mon + timedelta(days=7)

    # TC-MNU-01: Registrar menú del día
    resp_put = client.put(
        f"/api/v1/menus/{today.isoformat()}",
        headers=admin_headers,
        json={
            "entrada": "Causa rellena",
            "plato_fondo": "Lomo saltado",
            "bebida": "Chicha morada",
            "postre": "Mazamorra morada",
            "notes": "Porción generosa",
        },
    )
    assert resp_put.status_code == 200
    assert resp_put.json()["plato_fondo"] == "Lomo saltado"

    resp_today = client.get("/api/v1/menus/today", headers=admin_headers)
    assert resp_today.status_code == 200
    assert resp_today.json()["menu"]["entrada"] == "Causa rellena"
    assert resp_today.json()["whatsapp_share_url"].startswith("https://wa.me/")

    # TC-MNU-02: Planificar varios días de la semana y consultar GET /menus/week
    for offset, plato in [(0, "Arroz con pollo"), (1, "Seco de res"), (2, "Ají de gallina")]:
        d = mon + timedelta(days=offset)
        r = client.put(
            f"/api/v1/menus/{d.isoformat()}",
            headers=admin_headers,
            json={
                "entrada": f"Entrada {offset}",
                "plato_fondo": plato,
                "bebida": "Limonada",
                "postre": "Gelatina",
                "notes": "",
            },
        )
        assert r.status_code == 200

    resp_week = client.get("/api/v1/menus/week", headers=admin_headers, params={"week_start": mon.isoformat()})
    assert resp_week.status_code == 200
    week_data = resp_week.json()
    assert len(week_data["days"]) == 7
    assert week_data["days"][0]["menu"]["plato_fondo"] == "Arroz con pollo"
    assert week_data["days"][1]["menu"]["plato_fondo"] == "Seco de res"
    assert week_data["days"][2]["menu"]["plato_fondo"] == "Ají de gallina"

    # TC-MNU-03: Copiar semana anterior a semana siguiente
    resp_copy = client.post(
        "/api/v1/menus/copy-week",
        headers=admin_headers,
        json={
            "source_week_start": mon.isoformat(),
            "target_week_start": next_mon.isoformat(),
            "overwrite": True,
        },
    )
    assert resp_copy.status_code == 200
    copy_data = resp_copy.json()
    assert copy_data["copied_count"] >= 3
    assert copy_data["days"][0]["menu"]["plato_fondo"] == "Arroz con pollo"
    assert copy_data["days"][1]["menu"]["plato_fondo"] == "Seco de res"
    assert copy_data["days"][2]["menu"]["plato_fondo"] == "Ají de gallina"

    # TC-MNU-04: Vista pública sin autenticación + enlace wa.me
    resp_pub = client.get("/api/v1/public/menu/today", params={"date": mon.isoformat()})
    assert resp_pub.status_code == 200
    pub = resp_pub.json()
    assert pub["menu"]["plato_fondo"] == "Arroz con pollo"
    assert pub["whatsapp_share_url"].startswith("https://wa.me/")
    assert "Arroz con pollo" in unquote(pub["whatsapp_share_url"])


# ---------------------------------------------------------------------------
# TC-DEL-01..03 (Regla 2): Exclusión de suspendidos/morosos/vencidos/inactivos + sábado L-S
# ---------------------------------------------------------------------------


def test_rule2_daily_deliveries_eligibility_void_removal_and_saturday(
    client: TestClient,
    admin_headers: dict[str, str],
    make_client,
    make_plan,
    make_subscription,
    make_payment,
):
    today = today_lima()
    mon = week_monday(today)
    wed = mon + timedelta(days=2)  # Miércoles de esta semana (siempre L-V)
    sat = mon + timedelta(days=5)  # Sábado de esta semana

    plan_lv = make_plan(name="Entregas L-V", price=200.00, duration_type="mensual", service_days="lunes_a_viernes")
    plan_ls = make_plan(name="Entregas L-S", price=240.00, duration_type="mensual", service_days="lunes_a_sabado")

    # (1) Cliente activo al día L-V
    c_ok = make_client(full_name="Cliente Elegible LV", dni="61000001", phone="961000001", zone="Miraflores", route_order=1)
    s_ok = make_subscription(c_ok["id"], plan_lv["id"], mon)
    p_ok = make_payment(c_ok["id"], amount=200.00, method="yape", subscription_id=s_ok["id"], payment_date=today)

    # (2) Cliente suspendido en Miércoles
    c_susp = make_client(full_name="Cliente Suspendido", dni="61000002", phone="961000002", zone="Miraflores", route_order=2)
    s_susp = make_subscription(c_susp["id"], plan_lv["id"], mon)
    make_payment(c_susp["id"], amount=200.00, method="yape", subscription_id=s_susp["id"], payment_date=today)
    client.post(
        f"/api/v1/subscriptions/{s_susp['id']}/suspend",
        headers=admin_headers,
        json={"start_date": wed.isoformat(), "end_date": wed.isoformat(), "reason": "Cita médica"},
    )

    # (3) Cliente moroso (sin pagar)
    c_moroso = make_client(full_name="Cliente Moroso", dni="61000003", phone="961000003", zone="Miraflores", route_order=3)
    make_subscription(c_moroso["id"], plan_lv["id"], mon)

    # (4) Cliente con suscripción vencida
    plan_sem = make_plan(name="Semanal Vencido", price=60.00, duration_type="semanal", service_days="lunes_a_viernes")
    c_exp = make_client(full_name="Cliente Vencido", dni="61000004", phone="961000004", zone="Miraflores", route_order=4)
    make_subscription(c_exp["id"], plan_sem["id"], today - timedelta(days=30))

    # (5) Cliente inactivo
    c_inact = make_client(full_name="Cliente Inactivo", dni="61000005", phone="961000005", zone="Miraflores", route_order=5)
    s_inact = make_subscription(c_inact["id"], plan_lv["id"], mon)
    make_payment(c_inact["id"], amount=200.00, method="efectivo", subscription_id=s_inact["id"], payment_date=today)
    client.patch(f"/api/v1/clients/{c_inact['id']}/status", headers=admin_headers, json={"is_active": False})

    # (6) Cliente activo al día L-S (para verificar sábado)
    c_ls = make_client(full_name="Cliente Elegible LS", dni="61000006", phone="961000006", zone="San Isidro", route_order=1)
    s_ls = make_subscription(c_ls["id"], plan_ls["id"], mon)
    make_payment(c_ls["id"], amount=240.00, method="plin", subscription_id=s_ls["id"], payment_date=today)

    # TC-DEL-01 (Regla 2): En miércoles aparecen SOLO c_ok y c_ls
    r_wed = client.get("/api/v1/deliveries/daily", headers=admin_headers, params={"date": wed.isoformat()})
    assert r_wed.status_code == 200
    wed_client_ids = {item["client_id"] for item in r_wed.json()["items"]}
    assert wed_client_ids == {c_ok["id"], c_ls["id"]}

    # TC-DEL-03: En sábado aparece SOLO c_ls (L-V excluido)
    r_sat = client.get("/api/v1/deliveries/daily", headers=admin_headers, params={"date": sat.isoformat()})
    assert r_sat.status_code == 200
    sat_client_ids = {item["client_id"] for item in r_sat.json()["items"]}
    assert sat_client_ids == {c_ls["id"]}

    # TC-DEL-02 (Regla 2): Si se anula el pago de c_ok, su entrega 'pendiente' desaparece de la lista
    r_void = client.post(
        f"/api/v1/payments/{p_ok['payment']['id']}/void",
        headers=admin_headers,
        json={"void_reason": "Cheque rechazado"},
    )
    assert r_void.status_code == 200

    r_wed_after = client.get("/api/v1/deliveries/daily", headers=admin_headers, params={"date": wed.isoformat()})
    wed_ids_after = {item["client_id"] for item in r_wed_after.json()["items"]}
    assert c_ok["id"] not in wed_ids_after
    assert wed_ids_after == {c_ls["id"]}


# ---------------------------------------------------------------------------
# TC-DEL-04..09: Estados de entrega, RF-38 reponer/descontar idempotente, reordenamiento e historial
# ---------------------------------------------------------------------------


def test_deliveries_status_transitions_rf38_policies_reorder_and_history(
    client: TestClient,
    admin_headers: dict[str, str],
    operator_headers: dict[str, str],
    make_client,
    make_plan,
    make_subscription,
    make_payment,
):
    today = today_lima()
    mon = week_monday(today)
    tue = mon + timedelta(days=1)
    thu = mon + timedelta(days=3)

    # Plan S/ 200.00 / 20 días = S/ 10.00 tarifa diaria exacta
    plan = make_plan(name="Plan Delivery 200", price=200.00, duration_type="mensual", service_days="lunes_a_viernes")

    c1 = make_client(full_name="Zulema", dni="71000001", phone="971000001", zone="Surco", route_order=2)
    c2 = make_client(full_name="Alberto", dni="71000002", phone="971000002", zone="Barranco", route_order=1)
    c3 = make_client(full_name="Beatriz", dni="71000003", phone="971000003", zone="Surco", route_order=1)

    subs = {}
    for c in (c1, c2, c3):
        s = make_subscription(c["id"], plan["id"], mon)
        make_payment(c["id"], amount=200.00, method="yape", subscription_id=s["id"], payment_date=today)
        subs[c["id"]] = s

    # Operador consulta lista diaria del martes -> orden zone ASC, route_order ASC
    r_daily = client.get("/api/v1/deliveries/daily", headers=operator_headers, params={"date": tue.isoformat()})
    assert r_daily.status_code == 200
    items = r_daily.json()["items"]
    assert [i["client_id"] for i in items] == [c2["id"], c3["id"], c1["id"]]

    d_c2 = next(i for i in items if i["client_id"] == c2["id"])
    d_c3 = next(i for i in items if i["client_id"] == c3["id"])
    d_c1 = next(i for i in items if i["client_id"] == c1["id"])

    # TC-DEL-08: Reordenar ruta (RF-36)
    r_reorder = client.patch(
        "/api/v1/deliveries/reorder",
        headers=operator_headers,
        json={
            "items": [
                {"delivery_id": d_c1["id"], "zone": "Barranco", "route_order": 0},
            ]
        },
    )
    assert r_reorder.status_code == 200
    assert r_reorder.json()["updated"] == 1
    reordered = client.get("/api/v1/deliveries/daily", headers=operator_headers, params={"date": tue.isoformat()}).json()["items"]
    assert reordered[0]["client_id"] == c1["id"]

    # TC-DEL-04: Marcar como entregada (RF-35, RF-37) -> registra delivered_at
    r_ent = client.patch(
        f"/api/v1/deliveries/{d_c2['id']}",
        headers=operator_headers,
        json={"status": "entregada"},
    )
    assert r_ent.status_code == 200
    assert r_ent.json()["status"] == "entregada"
    assert r_ent.json()["delivered_at"] is not None

    # TC-DEL-05: Marcar como no_entregada sin motivo -> 400; con política 'reponer' -> extiende end_date +1 día hábil (idempotente)
    r_no_reason = client.patch(
        f"/api/v1/deliveries/{d_c3['id']}",
        headers=operator_headers,
        json={"status": "no_entregada", "failure_reason": "   "},
    )
    assert r_no_reason.status_code == 400

    orig_end_c3 = date.fromisoformat(subs[c3["id"]]["end_date"])
    r_rep = client.patch(
        f"/api/v1/deliveries/{d_c3['id']}",
        headers=operator_headers,
        json={"status": "no_entregada", "failure_reason": "Cliente de viaje", "non_delivery_policy": "reponer"},
    )
    assert r_rep.status_code == 200
    assert r_rep.json()["policy_applied"] is True
    expected_new_end = add_service_days(orig_end_c3, 1, "lunes_a_viernes")
    assert r_rep.json()["policy_effect"]["new_end_date"] == expected_new_end.isoformat()

    # Reintentar update no_entregada NO duplica reposición (idempotencia RF-38)
    r_rep_again = client.patch(
        f"/api/v1/deliveries/{d_c3['id']}",
        headers=operator_headers,
        json={"status": "no_entregada", "failure_reason": "Cliente de viaje actualizado", "non_delivery_policy": "reponer"},
    )
    assert r_rep_again.status_code == 200
    assert r_rep_again.json()["policy_effect"].get("already_applied") is True
    sub_c3_after = client.get(f"/api/v1/subscriptions/{subs[c3['id']]['id']}", headers=admin_headers).json()
    assert sub_c3_after["end_date"] == expected_new_end.isoformat()

    # TC-DEL-06: Política 'descontar' acredita tarifa diaria exacta (S/ 10.00) a credit_balance
    r_desc = client.patch(
        f"/api/v1/deliveries/{d_c1['id']}",
        headers=operator_headers,
        json={"status": "no_entregada", "failure_reason": "Dirección cerrada", "non_delivery_policy": "descontar"},
    )
    assert r_desc.status_code == 200
    assert r_desc.json()["policy_effect"]["credit_added"] == 10.0
    c1_detail = client.get(f"/api/v1/clients/{c1['id']}", headers=admin_headers).json()
    assert c1_detail["credit_balance"] == 10.0

    # TC-DEL-07: Marcar entrega del jueves como reprogramada
    d_thu = client.get("/api/v1/deliveries/daily", headers=operator_headers, params={"date": thu.isoformat()}).json()["items"]
    d_c2_thu = next(i for i in d_thu if i["client_id"] == c2["id"])
    next_fri = thu + timedelta(days=1)
    r_reprog = client.patch(
        f"/api/v1/deliveries/{d_c2_thu['id']}",
        headers=operator_headers,
        json={"status": "reprogramada", "rescheduled_to_date": next_fri.isoformat()},
    )
    assert r_reprog.status_code == 200
    assert r_reprog.json()["status"] == "reprogramada"
    assert r_reprog.json()["rescheduled_to_date"] == next_fri.isoformat()

    # TC-DEL-09: Historial filtrado por client_id y rango de fechas (RF-39)
    hist = client.get(
        "/api/v1/deliveries",
        headers=operator_headers,
        params={"client_id": c2["id"], "date_from": mon.isoformat(), "date_to": thu.isoformat()},
    ).json()
    assert len(hist) == 2
    assert all(item["client_id"] == c2["id"] for item in hist)


# ---------------------------------------------------------------------------
# TC-NOT-01, TC-NOT-02, TC-RPT-01..04, TC-CFG-01..03, TC-NFR-01:
# Notificaciones, Dashboard, Reportes (JSON/XLSX/PDF), Business/Logo, Audit, Backup, Health
# ---------------------------------------------------------------------------


def test_notifications_dashboard_reports_exports_business_audit_backups_and_health(
    client: TestClient,
    admin_headers: dict[str, str],
    fake_png_bytes: bytes,
    make_client,
    make_plan,
    make_subscription,
    make_payment,
):
    today = today_lima()
    mon = week_monday(today)

    # TC-CFG-01 (RF-49): Actualizar configuración del negocio y subir logo
    r_biz = client.put(
        "/api/v1/business",
        headers=admin_headers,
        json={
            "business_name": "Pensión Sabor Criollo",
            "ruc": "20987654321",
            "phone": "999888777",
            "address": "Av. Brasil 1500",
            "default_non_delivery_policy": "reponer",
        },
    )
    assert r_biz.status_code == 200
    assert r_biz.json()["business_name"] == "Pensión Sabor Criollo"

    r_logo_up = client.post(
        "/api/v1/business/logo",
        headers=admin_headers,
        files={"file": ("logo.png", fake_png_bytes, "image/png")},
    )
    assert r_logo_up.status_code == 200
    assert r_logo_up.json()["logo_url"] == "/api/v1/business/logo"

    r_logo_get = client.get("/api/v1/business/logo")  # público
    assert r_logo_get.status_code == 200
    assert r_logo_get.headers["content-type"] == "image/png"
    assert r_logo_get.content == fake_png_bytes

    r_biz_pub = client.get("/api/v1/business/public")
    assert r_biz_pub.status_code == 200
    assert r_biz_pub.json()["ruc"] == "20987654321"

    # Preparar clientes: uno por_vencer, uno vencido (moroso), uno activo al día
    p_sem = make_plan(name="Plan Semanal Notif", price=60.00, duration_type="semanal", service_days="lunes_a_viernes")
    p_men = make_plan(name="Plan Mensual Report", price=200.00, duration_type="mensual", service_days="lunes_a_viernes")

    # Cliente por_vencer
    chosen_start = None
    for dback in range(10, -1, -1):
        cand = today - timedelta(days=dback)
        ed = calculate_end_date(cand, 5, "lunes_a_viernes")
        if 0 <= (ed - today).days <= 3:
            chosen_start = cand
            break
    assert chosen_start is not None
    c_soon = make_client(full_name="Elena PorVencer", dni="81000001", phone="981000001")
    s_soon = make_subscription(c_soon["id"], p_sem["id"], chosen_start)
    make_payment(c_soon["id"], amount=60.00, method="yape", subscription_id=s_soon["id"], payment_date=today)

    # Cliente vencido + moroso
    c_exp = make_client(full_name="Jorge Vencido", dni="81000002", phone="981000002")
    make_subscription(c_exp["id"], p_sem["id"], today - timedelta(days=20))

    # Cliente activo con pago válido + un pago anulado
    c_act = make_client(full_name="Valeria Activa", dni="81000003", phone="981000003")
    s_act = make_subscription(c_act["id"], p_men["id"], mon)
    make_payment(c_act["id"], amount=200.00, method="plin", subscription_id=s_act["id"], payment_date=today)
    p_extra = make_payment(c_act["id"], amount=50.00, method="efectivo", payment_date=today)
    client.post(f"/api/v1/payments/{p_extra['payment']['id']}/void", headers=admin_headers, json={"void_reason": "Error caja"})

    # Generar al menos una entrega
    client.get("/api/v1/deliveries/daily", headers=admin_headers, params={"date": (mon + timedelta(days=1)).isoformat()})

    # TC-NOT-01 & TC-NOT-02: Notificaciones + URLs WhatsApp en español
    r_notif = client.get("/api/v1/notifications", headers=admin_headers)
    assert r_notif.status_code == 200
    notif = r_notif.json()
    assert notif["expiring_count"] == 1
    assert notif["expired_count"] == 1
    assert notif["total_alerts"] == 2
    wa_renew = notif["expiring_soon"][0]["whatsapp_renewal_url"]
    wa_coll = notif["expired"][0]["whatsapp_collection_url"]
    assert wa_renew.startswith("https://wa.me/51981000001?text=")
    assert "Elena PorVencer" in unquote(wa_renew)
    assert "Pensión Sabor Criollo" in unquote(wa_renew)
    assert wa_coll.startswith("https://wa.me/51981000002?text=")
    assert "Jorge Vencido" in unquote(wa_coll)

    # TC-RPT-01: Dashboard KPIs y gráfico de últimos 6 meses (RF-43, RF-44)
    r_dash = client.get("/api/v1/dashboard", headers=admin_headers)
    assert r_dash.status_code == 200
    dash = r_dash.json()
    assert dash["monthly_income"] == 260.0  # 60 + 200 (excluye 50 anulado)
    assert dash["active_clients_count"] == 2  # c_soon (por_vencer -> activo) + c_act (activa -> activo)
    assert dash["expiring_subscriptions_count"] == 1
    assert dash["morosos_count"] == 1
    assert len(dash["income_last_6_months"]) == 6
    assert dash["income_last_6_months"][-1]["total"] == 260.0

    # TC-RPT-02..04: Reportes de Pagos, Deudas y Entregas en JSON, XLSX (openpyxl) y PDF (%PDF)
    for endpoint in ("/api/v1/reports/payments", "/api/v1/reports/debts", "/api/v1/reports/deliveries"):
        r_json = client.get(endpoint, headers=admin_headers, params={"export": "json"})
        assert r_json.status_code == 200

        r_xlsx = client.get(endpoint, headers=admin_headers, params={"export": "xlsx"})
        assert r_xlsx.status_code == 200
        assert r_xlsx.content.startswith(b"PK")
        wb = openpyxl.load_workbook(BytesIO(r_xlsx.content))
        assert len(wb.sheetnames) >= 1
        ws = wb.active
        assert ws.max_row >= 2

        r_pdf = client.get(endpoint, headers=admin_headers, params={"export": "pdf"})
        assert r_pdf.status_code == 200
        assert r_pdf.headers["content-type"] == "application/pdf"
        assert r_pdf.content.startswith(b"%PDF")

    # Verificar filtro por método en reporte de pagos
    r_plin = client.get("/api/v1/reports/payments", headers=admin_headers, params={"method": "plin"}).json()
    assert r_plin["total_amount"] == 200.0
    assert r_plin["count"] == 1

    # TC-CFG-02: Auditoría registra acciones de suscripción, pago y anulación (RF-50)
    r_audit = client.get("/api/v1/audit-logs", headers=admin_headers)
    assert r_audit.status_code == 200
    logs = r_audit.json()
    actions_found = {(l["entity_type"], l["action"]) for l in logs}
    assert ("subscription", "CREATE") in actions_found
    assert ("payment", "CREATE") in actions_found
    assert ("payment", "VOID") in actions_found
    assert ("business", "UPDATE") in actions_found

    # TC-CFG-03: Backup manual, listado y descarga de archivo SQLite válido (RF-51)
    r_bkp_run = client.post("/api/v1/backups/run", headers=admin_headers)
    assert r_bkp_run.status_code == 201
    bkp_info = r_bkp_run.json()
    assert bkp_info["filename"].startswith("pension_backup_")
    assert bkp_info["filename"].endswith(".db")
    assert bkp_info["size_bytes"] > 0

    r_bkp_list = client.get("/api/v1/backups", headers=admin_headers)
    assert r_bkp_list.status_code == 200
    assert any(b["filename"] == bkp_info["filename"] for b in r_bkp_list.json()["backups"])

    r_bkp_dl = client.get(f"/api/v1/backups/{bkp_info['filename']}/download", headers=admin_headers)
    assert r_bkp_dl.status_code == 200
    assert r_bkp_dl.content.startswith(b"SQLite format 3\x00")

    # TC-NFR-01: Endpoint /health sin autenticación
    r_health = client.get("/health")
    assert r_health.status_code == 200
    h = r_health.json()
    assert h["status"] == "ok"
    assert h["database"] == "connected"
    assert h["timezone"] == "America/Lima"
    assert h["version"] == "1.0.0"
