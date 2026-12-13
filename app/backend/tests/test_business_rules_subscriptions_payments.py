from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from app.utils.time_utils import (
    add_service_days,
    calculate_end_date,
    count_service_days,
    plan_total_service_days,
    to_decimal,
    today_lima,
)


# ---------------------------------------------------------------------------
# Pruebas unitarias de fechas, días hábiles y precisión Decimal
# ---------------------------------------------------------------------------


def test_unit_service_day_calculations_and_decimal_precision():
    # Semanal L-V iniciando lunes 2026-06-01 -> termina viernes 2026-06-05 (TC-SUB-01)
    assert plan_total_service_days("semanal", "lunes_a_viernes") == 5
    assert calculate_end_date(date(2026, 6, 1), 5, "lunes_a_viernes") == date(2026, 6, 5)

    # Mensual L-S iniciando lunes 2026-06-01 -> 24 días -> sábado 2026-06-27 (TC-SUB-02)
    assert plan_total_service_days("mensual", "lunes_a_sabado") == 24
    assert calculate_end_date(date(2026, 6, 1), 24, "lunes_a_sabado") == date(2026, 6, 27)

    # Conteo de días suspendidos cruzando fin de semana: Vie 2026-06-05 a Lun 2026-06-08 en L-V = 2 días
    assert count_service_days(date(2026, 6, 5), date(2026, 6, 8), "lunes_a_viernes") == 2
    assert count_service_days(date(2026, 6, 5), date(2026, 6, 8), "lunes_a_sabado") == 3

    # Extensión saltando fin de semana: Vie 2026-06-05 + 3 días L-V -> Mié 2026-06-10
    assert add_service_days(date(2026, 6, 5), 3, "lunes_a_viernes") == date(2026, 6, 10)

    # Aritmética Decimal exacta sin error binario float
    assert to_decimal("0.1") + to_decimal("0.2") == Decimal("0.30")
    assert to_decimal("199.99") - to_decimal("66.66") - to_decimal("133.33") == Decimal("0.00")


# ---------------------------------------------------------------------------
# TC-SUB-01, TC-SUB-02, TC-SUB-03, TC-SUB-04: RF-16, RF-17 y Regla 1
# ---------------------------------------------------------------------------


def test_rule1_end_date_auto_expiry_and_por_vencer_transitions(
    client: TestClient,
    admin_headers: dict[str, str],
    make_client,
    make_plan,
    make_subscription,
    make_payment,
):
    today = today_lima()

    # TC-SUB-01 & TC-SUB-02: verificar fechas exactas vía API
    p_sem_lv = make_plan(name="Semanal L-V", price=60.00, duration_type="semanal", service_days="lunes_a_viernes")
    p_men_ls = make_plan(name="Mensual L-S", price=280.00, duration_type="mensual", service_days="lunes_a_sabado")

    c1 = make_client()
    sub1 = make_subscription(c1["id"], p_sem_lv["id"], date(2026, 6, 1))
    assert sub1["end_date"] == "2026-06-05"
    assert sub1["pending_balance"] == 60.0

    c2 = make_client()
    sub2 = make_subscription(c2["id"], p_men_ls["id"], date(2026, 6, 1))
    assert sub2["end_date"] == "2026-06-27"

    # TC-SUB-03 (Regla 1): Auto-vencimiento cuando today > end_date
    c_exp = make_client()
    past_start = today - timedelta(days=30)
    sub_exp = make_subscription(c_exp["id"], p_sem_lv["id"], past_start)
    assert sub_exp["end_date"] < today.isoformat()
    assert sub_exp["status"] == "vencida"

    # TC-SUB-04 (Regla 1): Transición a por_vencer cuando faltan 0..3 días y activa cuando faltan 4+ días
    # Encontrar fecha de inicio para plan semanal L-V cuyo end_date quede entre hoy y hoy+3 días
    chosen_start = None
    for delta_back in range(10, -1, -1):
        cand = today - timedelta(days=delta_back)
        ed = calculate_end_date(cand, 5, "lunes_a_viernes")
        if 0 <= (ed - today).days <= 3:
            chosen_start = cand
            break
    assert chosen_start is not None

    c_soon = make_client()
    sub_soon = make_subscription(c_soon["id"], p_sem_lv["id"], chosen_start)
    assert sub_soon["status"] == "pendiente_pago"
    pay_soon = make_payment(c_soon["id"], amount=60.00, method="efectivo", subscription_id=sub_soon["id"], payment_date=today)
    assert pay_soon["subscription_status"] == "por_vencer"

    # Suscripción con 4+ días restantes -> queda en estado "activa"
    c_act = make_client()
    sub_act = make_subscription(c_act["id"], p_men_ls["id"], today)
    pay_act = make_payment(c_act["id"], amount=280.00, method="yape", subscription_id=sub_act["id"], payment_date=today)
    assert pay_act["subscription_status"] == "activa"


# ---------------------------------------------------------------------------
# TC-SUB-05, TC-SUB-06, TC-SUB-09: Regla 6 (Suspensión extiende end_date) y RF-21
# ---------------------------------------------------------------------------


def test_rule6_suspension_extends_end_date_and_rf21_no_duplicate_live_subscription(
    client: TestClient,
    admin_headers: dict[str, str],
    make_client,
    make_plan,
    make_subscription,
    make_payment,
):
    today = today_lima()
    # Usar lunes de la próxima semana para fechas limpias y determinísticas en el futuro
    next_monday = today + timedelta(days=(7 - today.weekday()))

    plan_lv = make_plan(name="Plan Susp L-V", price=200.00, duration_type="mensual", service_days="lunes_a_viernes")
    cli = make_client()
    sub = make_subscription(cli["id"], plan_lv["id"], next_monday)

    # RF-21: No permitir segunda suscripción viva mientras existe pendiente_pago / activa / suspendida
    dup_resp = client.post(
        "/api/v1/subscriptions",
        headers=admin_headers,
        json={"client_id": cli["id"], "plan_id": plan_lv["id"], "start_date": next_monday.isoformat()},
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json().get("code") == "ACTIVE_SUBSCRIPTION_EXISTS"

    # Pagar al 100% para activar
    make_payment(cli["id"], amount=200.00, method="yape", subscription_id=sub["id"], payment_date=today)
    orig_end = date.fromisoformat(sub["end_date"])

    # TC-SUB-05: Suspender Mié a Vie (3 días de servicio) -> extiende end_date exactamente 3 días hábiles
    wed = next_monday + timedelta(days=2)
    fri = next_monday + timedelta(days=4)
    resp_s1 = client.post(
        f"/api/v1/subscriptions/{sub['id']}/suspend",
        headers=admin_headers,
        json={"start_date": wed.isoformat(), "end_date": fri.isoformat(), "reason": "Viaje familiar"},
    )
    assert resp_s1.status_code == 200
    body1 = resp_s1.json()
    assert body1["suspension"]["suspended_service_days"] == 3
    expected_end_1 = add_service_days(orig_end, 3, "lunes_a_viernes")
    assert body1["suspension"]["new_end_date"] == expected_end_1.isoformat()
    assert body1["subscription"]["end_date"] == expected_end_1.isoformat()

    # Solapamiento con suspensión existente -> 409
    resp_overlap = client.post(
        f"/api/v1/subscriptions/{sub['id']}/suspend",
        headers=admin_headers,
        json={"start_date": (wed + timedelta(days=1)).isoformat(), "end_date": (fri + timedelta(days=1)).isoformat(), "reason": "Solapada"},
    )
    assert resp_overlap.status_code == 409

    # TC-SUB-06: Suspensión que cruza fin de semana (Vie de semana 2 a Lun de semana 3) -> cuenta solo 2 días L-V
    fri_w2 = next_monday + timedelta(days=11)  # Viernes
    mon_w3 = next_monday + timedelta(days=14)  # Lunes
    resp_s2 = client.post(
        f"/api/v1/subscriptions/{sub['id']}/suspend",
        headers=admin_headers,
        json={"start_date": fri_w2.isoformat(), "end_date": mon_w3.isoformat(), "reason": "Descanso"},
    )
    assert resp_s2.status_code == 200
    body2 = resp_s2.json()
    assert body2["suspension"]["suspended_service_days"] == 2
    expected_end_2 = add_service_days(expected_end_1, 2, "lunes_a_viernes")
    assert body2["subscription"]["end_date"] == expected_end_2.isoformat()


# ---------------------------------------------------------------------------
# TC-PAY-01, TC-PAY-02, TC-PAY-04: Reglas 3 y 4 (Saldo Decimal, Parciales, Activación RF-25, Anulación)
# ---------------------------------------------------------------------------


def test_rules_3_and_4_partial_payments_auto_activate_and_void_with_audit(
    client: TestClient,
    admin_headers: dict[str, str],
    make_client,
    make_plan,
    make_subscription,
):
    today = today_lima()
    plan = make_plan(name="Plan Exacto", price="199.99", duration_type="mensual", service_days="lunes_a_viernes")
    cli = make_client()
    sub = make_subscription(cli["id"], plan["id"], today)
    assert sub["status"] == "pendiente_pago"
    assert sub["pending_balance"] == 199.99

    # TC-PAY-01 (Regla 3): Pago parcial 1 -> saldo pendiente exacto, sigue pendiente_pago
    r1 = client.post(
        "/api/v1/payments",
        headers=admin_headers,
        json={
            "client_id": cli["id"],
            "subscription_id": sub["id"],
            "amount": "66.66",
            "payment_date": today.isoformat(),
            "method": "yape",
            "operation_number": "YAPE-001",
        },
    )
    assert r1.status_code == 201
    p1 = r1.json()
    assert p1["subscription_pending_balance"] == 133.33
    assert p1["subscription_status"] == "pendiente_pago"

    # TC-PAY-02 (RF-25, Regla 3): Pago parcial 2 completa el saldo -> activa automáticamente
    r2 = client.post(
        "/api/v1/payments",
        headers=admin_headers,
        json={
            "client_id": cli["id"],
            "subscription_id": sub["id"],
            "amount": "133.33",
            "payment_date": today.isoformat(),
            "method": "plin",
            "operation_number": "PLIN-002",
        },
    )
    assert r2.status_code == 201
    p2 = r2.json()
    assert p2["subscription_pending_balance"] == 0.0
    assert p2["subscription_status"] == "activa"

    # Dashboard muestra ingreso de 199.99 antes de anular
    dash_before = client.get("/api/v1/dashboard", headers=admin_headers).json()
    assert dash_before["monthly_income"] == 199.99

    # TC-PAY-04 (Regla 4): Anular sin motivo falla con 422
    p2_id = p2["payment"]["id"]
    r_void_no_reason = client.post(
        f"/api/v1/payments/{p2_id}/void",
        headers=admin_headers,
        json={"void_reason": ""},
    )
    assert r_void_no_reason.status_code == 422

    # Anular con motivo obligatorio -> excluye de ingresos y saldos, revierte suscripción a pendiente_pago
    r_void = client.post(
        f"/api/v1/payments/{p2_id}/void",
        headers=admin_headers,
        json={"void_reason": "Duplicado por error de digitación"},
    )
    assert r_void.status_code == 200
    void_data = r_void.json()
    assert void_data["payment"]["is_voided"] is True
    assert void_data["payment"]["void_reason"] == "Duplicado por error de digitación"
    assert void_data["payment"]["voided_by"] is not None
    assert void_data["payment"]["voided_at"] is not None
    assert void_data["subscription_pending_balance"] == 133.33
    assert void_data["subscription_status"] == "pendiente_pago"

    # Dashboard y reporte excluyen el pago anulado
    dash_after = client.get("/api/v1/dashboard", headers=admin_headers).json()
    assert dash_after["monthly_income"] == 66.66

    rpt = client.get("/api/v1/reports/payments", headers=admin_headers).json()
    assert rpt["total_amount"] == 66.66
    assert rpt["count"] == 1

    # Auditoría registra el evento VOID
    logs = client.get(
        "/api/v1/audit-logs",
        headers=admin_headers,
        params={"entity_type": "payment", "entity_id": p2_id},
    ).json()
    assert any(entry["action"] == "VOID" and entry["details"].get("void_reason") == "Duplicado por error de digitación" for entry in logs)

    # Recibo PDF del pago anulado incluye sello ANULADO
    pdf_void = client.get(f"/api/v1/payments/{p2_id}/receipt", headers=admin_headers)
    assert pdf_void.status_code == 200
    assert pdf_void.content.startswith(b"%PDF")
    assert b"ANULADO" in pdf_void.content


# ---------------------------------------------------------------------------
# TC-PAY-07, TC-PAY-08, TC-SUB-07: Regla 5 (Sobrepago, saldo a favor, pago adelantado y renovación)
# ---------------------------------------------------------------------------


def test_rule5_overpayment_advance_payment_and_renewal_credit_application(
    client: TestClient,
    admin_headers: dict[str, str],
    make_client,
    make_plan,
    make_subscription,
    make_payment,
):
    today = today_lima()
    plan = make_plan(name="Plan Credito", price=100.00, duration_type="semanal", service_days="lunes_a_viernes")

    # 1. Sobrepago (TC-PAY-07): deuda S/ 100.00, cliente paga S/ 140.00 -> S/ 40.00 saldo a favor
    cli = make_client()
    past_start = today - timedelta(days=25)  # ya vencida para probar renovación 1 clic
    sub_old = make_subscription(cli["id"], plan["id"], past_start)
    assert sub_old["status"] == "vencida"

    pay_over = make_payment(cli["id"], amount=140.00, method="transferencia", subscription_id=sub_old["id"], payment_date=today)
    assert pay_over["payment"]["applied_amount"] == 100.0
    assert pay_over["payment"]["credit_generated"] == 40.0
    assert pay_over["subscription_pending_balance"] == 0.0
    assert pay_over["client_credit_balance"] == 40.0

    # Renovar con 1 clic (RF-19, RF-29) -> descuenta automáticamente los S/ 40.00 de saldo a favor
    resp_renew = client.post(
        f"/api/v1/subscriptions/{sub_old['id']}/renew",
        headers=admin_headers,
        json={},
    )
    assert resp_renew.status_code == 201
    renew_body = resp_renew.json()
    assert renew_body["previous_subscription_id"] == sub_old["id"]
    assert renew_body["credit_applied"] == 40.0
    assert renew_body["pending_balance"] == 60.0
    assert renew_body["subscription"]["status"] == "pendiente_pago"

    cli_after_renew = client.get(f"/api/v1/clients/{cli['id']}", headers=admin_headers).json()
    assert cli_after_renew["credit_balance"] == 0.0

    # Intentar anular el sobrepago cuyo saldo a favor ya se consumió -> 409 Conflict
    resp_void_consumed = client.post(
        f"/api/v1/payments/{pay_over['payment']['id']}/void",
        headers=admin_headers,
        json={"void_reason": "Intento tras consumo de crédito"},
    )
    assert resp_void_consumed.status_code == 409

    # 2. Pago adelantado sin suscripción pendiente (TC-PAY-08) cubre 100% de la siguiente suscripción
    cli2 = make_client()
    adv = make_payment(cli2["id"], amount=120.00, method="efectivo", payment_date=today)
    assert adv["payment"]["applied_amount"] == 0.0
    assert adv["payment"]["credit_generated"] == 120.0
    assert adv["client_credit_balance"] == 120.0

    # El pago adelantado sí cuenta en ingresos del mes
    dash = client.get("/api/v1/dashboard", headers=admin_headers).json()
    assert dash["monthly_income"] == 260.0  # 140 + 120 (sin duplicar los 40 internos)

    # Al asignar un plan de S/ 100.00 a cli2, nace pagado (activa/por_vencer) y sobran S/ 20.00 de saldo a favor
    sub2 = make_subscription(cli2["id"], plan["id"], today + timedelta(days=5))
    assert sub2["credit_applied"] == 100.0
    assert sub2["pending_balance"] == 0.0
    assert sub2["status"] in ("activa", "por_vencer")
    cli2_after = client.get(f"/api/v1/clients/{cli2['id']}", headers=admin_headers).json()
    assert cli2_after["credit_balance"] == 20.0


# ---------------------------------------------------------------------------
# TC-SUB-08: Cambio de plan a mitad del periodo con prorrateo (upgrade & downgrade)
# ---------------------------------------------------------------------------


def test_mid_period_plan_change_upgrade_and_downgrade(
    client: TestClient,
    admin_headers: dict[str, str],
    make_client,
    make_plan,
    make_subscription,
    make_payment,
):
    today = today_lima()
    monday = today - timedelta(days=today.weekday())

    # Plan básico S/ 200 (20 días -> S/ 10/día) y Plan premium S/ 300 (20 días -> S/ 15/día)
    p_basic = make_plan(name="Mensual Básico", price=200.00, duration_type="mensual", service_days="lunes_a_viernes")
    p_premium = make_plan(name="Mensual Premium", price=300.00, duration_type="mensual", service_days="lunes_a_viernes")

    # 1. UPGRADE (Básico -> Premium)
    c_up = make_client()
    s_up = make_subscription(c_up["id"], p_basic["id"], monday)
    make_payment(c_up["id"], amount=200.00, method="yape", subscription_id=s_up["id"], payment_date=today)

    expected_remaining = count_service_days(today, date.fromisoformat(s_up["end_date"]), "lunes_a_viernes")
    assert expected_remaining > 0

    r_up = client.post(
        f"/api/v1/subscriptions/{s_up['id']}/change-plan",
        headers=admin_headers,
        json={"new_plan_id": p_premium["id"]},
    )
    assert r_up.status_code == 200
    up_body = r_up.json()
    assert up_body["remaining_days"] == expected_remaining
    assert up_body["unused_value"] == float(Decimal("10.00") * expected_remaining)
    assert up_body["new_prorated_cost"] == float(Decimal("15.00") * expected_remaining)
    assert up_body["difference"] == float(Decimal("5.00") * expected_remaining)
    assert up_body["amount_to_pay"] == up_body["difference"]
    assert up_body["new_subscription"]["pending_balance"] == up_body["difference"]
    assert up_body["new_subscription"]["status"] == "pendiente_pago"

    old_up = client.get(f"/api/v1/subscriptions/{s_up['id']}", headers=admin_headers).json()
    assert old_up["status"] == "cancelada"

    # 2. DOWNGRADE (Premium -> Básico)
    c_down = make_client()
    s_down = make_subscription(c_down["id"], p_premium["id"], monday)
    make_payment(c_down["id"], amount=300.00, method="plin", subscription_id=s_down["id"], payment_date=today)

    r_down = client.post(
        f"/api/v1/subscriptions/{s_down['id']}/change-plan",
        headers=admin_headers,
        json={"new_plan_id": p_basic["id"]},
    )
    assert r_down.status_code == 200
    down_body = r_down.json()
    expected_credit = float(Decimal("5.00") * expected_remaining)
    assert down_body["difference"] == -expected_credit
    assert down_body["credit_generated"] == expected_credit
    assert down_body["amount_to_pay"] == 0.0
    assert down_body["new_subscription"]["pending_balance"] == 0.0
    assert down_body["new_subscription"]["status"] in ("activa", "por_vencer")

    c_down_detail = client.get(f"/api/v1/clients/{c_down['id']}", headers=admin_headers).json()
    assert c_down_detail["credit_balance"] == expected_credit


# ---------------------------------------------------------------------------
# TC-PAY-03, TC-PAY-05, TC-PAY-06: Voucher, Recibo PDF, Morosos ordenados por atraso
# ---------------------------------------------------------------------------


def test_voucher_upload_pdf_receipt_and_morosos_sorting(
    client: TestClient,
    admin_headers: dict[str, str],
    fake_png_bytes: bytes,
    fake_jpeg_bytes: bytes,
    make_client,
    make_plan,
    make_subscription,
    make_payment,
):
    today = today_lima()
    plan = make_plan(name="Plan Comprobante", price=120.00, duration_type="semanal", service_days="lunes_a_viernes")

    # Configurar nombre del negocio para verificarlo en el recibo PDF (RF-49)
    client.put(
        "/api/v1/business",
        headers=admin_headers,
        json={
            "business_name": "Pensión La Delicia QA",
            "ruc": "20123456789",
            "phone": "988776655",
            "address": "Av. Larco 777",
            "default_non_delivery_policy": "reponer",
        },
    )

    c1 = make_client(full_name="Lucía Mendoza", dni="41234567", phone="941234567")
    sub1 = make_subscription(c1["id"], plan["id"], today)
    pay = make_payment(c1["id"], amount=120.00, method="yape", subscription_id=sub1["id"], payment_date=today)
    pay_id = pay["payment"]["id"]

    # TC-PAY-03: Subir voucher PNG válido y descargarlo
    r_up_png = client.post(
        f"/api/v1/payments/{pay_id}/voucher",
        headers=admin_headers,
        files={"file": ("comprobante.png", fake_png_bytes, "image/png")},
    )
    assert r_up_png.status_code == 200
    assert r_up_png.json()["voucher_url"] == f"/api/v1/payments/{pay_id}/voucher"

    r_get_png = client.get(f"/api/v1/payments/{pay_id}/voucher", headers=admin_headers)
    assert r_get_png.status_code == 200
    assert r_get_png.headers["content-type"] == "image/png"
    assert r_get_png.content == fake_png_bytes

    # Reemplazar por JPEG válido
    r_up_jpg = client.post(
        f"/api/v1/payments/{pay_id}/voucher",
        headers=admin_headers,
        files={"file": ("voucher.jpg", fake_jpeg_bytes, "image/jpeg")},
    )
    assert r_up_jpg.status_code == 200
    r_get_jpg = client.get(f"/api/v1/payments/{pay_id}/voucher", headers=admin_headers)
    assert r_get_jpg.status_code == 200
    assert r_get_jpg.headers["content-type"] == "image/jpeg"

    # TC-PAY-05: Descargar recibo PDF válido con datos del negocio
    r_pdf = client.get(f"/api/v1/payments/{pay_id}/receipt", headers=admin_headers)
    assert r_pdf.status_code == 200
    assert r_pdf.headers["content-type"] == "application/pdf"
    assert r_pdf.content.startswith(b"%PDF")
    assert b"La Delicia QA" in r_pdf.content
    assert b"20123456789" in r_pdf.content

    # TC-PAY-06: Lista de morosos ordenada descendentemente por days_overdue
    c_old = make_client(full_name="Moroso Muy Atrasado", dni="51111111", phone="951111111")
    c_new = make_client(full_name="Moroso Reciente", dni="52222222", phone="952222222")

    # c_old venció hace ~20 días, c_new venció hace ~9 días
    make_subscription(c_old["id"], plan["id"], today - timedelta(days=28))
    make_subscription(c_new["id"], plan["id"], today - timedelta(days=15))

    morosos = client.get("/api/v1/payments/morosos", headers=admin_headers).json()
    assert len(morosos) == 2
    assert morosos[0]["client_id"] == c_old["id"]
    assert morosos[1]["client_id"] == c_new["id"]
    assert morosos[0]["days_overdue"] > morosos[1]["days_overdue"] > 0
    assert morosos[0]["whatsapp_collection_url"].startswith("https://wa.me/51951111111?text=")
