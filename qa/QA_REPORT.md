# Reporte de Aseguramiento de Calidad (QA Report — Gate 2)

- **Proyecto:** Sistema de Gestión de Pensión de Comidas
- **Fase:** Fase 3 — QA Automatizado y Verificación en Contenedor Docker (Gate 2)
- **Fecha de ejecución:** 13/12/2026 (hora `America/Lima`)
- **Veredicto Gate 2:** **APROBADO (100% EN VERDE)** — Habilitado para Fase 4 (Despliegue en AWS EC2)

---

## 1. Resumen Ejecutivo

| Validación | Resultado | Detalle |
|---|---|---|
| Suite automatizada `pytest` (`app/backend/tests/`) | **25 PASSED / 0 FAILED / 0 SKIPPED** | Ejecución completa en 46.15s con SQLite aislado por test |
| Reglas de Negocio Clave (6/6) | **6 / 6 VERIFICADAS** | 100% cobertura incluyendo casos borde y precisión `Decimal(10, 2)` |
| Requerimientos Funcionales (`RF-01`..`RF-51`) | **51 / 51 VERIFICADOS** | Todos los 10 módulos probados extremo a extremo |
| Seguridad & RNFs | **VERIFICADO** | bcrypt `$2b$`, lockout `423`, inactividad 30 min, RBAC `403`, anti-SQLi, magic-bytes upload, anti path-traversal |
| Build real Docker (`docker build -t pension-qa:test app/`) | **EXIT CODE 0** | Multi-stage Node 20 (Vite `✓ 2201 modules`) + Python 3.12-slim |
| Smoke & E2E en Contenedor Docker Vivo (`127.0.0.1:18000`) | **100% PASSED** | `/health` `200 OK` (41.7 ms), SPA `/` `200 OK` (93.1 ms), flujo E2E completo |
| Defectos de aplicación abiertos | **0** | Ningún bug detectado en `app/backend/` ni `app/frontend/` |

---

## 2. Evidencia de Suite Automatizada (`pytest`)

### Comando ejecutado
```powershell
& "app\backend\.venv\Scripts\pytest.exe" "app\backend\tests" -v
```

### Salida real
```text
============================= test session starts =============================
platform win32 -- Python 3.12.3, pytest-8.4.2, pluggy-1.7.0
collecting ... collected 25 items

app\backend\tests\test_auth_security.py::test_login_valid_admin_and_bcrypt_hash PASSED [  4%]
app\backend\tests\test_auth_security.py::test_login_failure_and_5_attempts_lockout_423 PASSED [  8%]
app\backend\tests\test_auth_security.py::test_logout_revokes_session_token PASSED [ 12%]
app\backend\tests\test_auth_security.py::test_session_30_min_inactivity_expiration_and_sliding_renewal PASSED [ 16%]
app\backend\tests\test_auth_security.py::test_forgot_and_reset_password_flow PASSED [ 20%]
app\backend\tests\test_auth_security.py::test_rbac_operator_allowed_and_forbidden_routes PASSED [ 24%]
app\backend\tests\test_auth_security.py::test_admin_crud_users_and_deactivation_revokes_session PASSED [ 28%]
app\backend\tests\test_auth_security.py::test_private_endpoints_require_auth PASSED [ 32%]
app\backend\tests\test_auth_security.py::test_sql_injection_protection PASSED [ 36%]
app\backend\tests\test_auth_security.py::test_invalid_upload_rejected_and_backup_path_traversal_blocked PASSED [ 40%]
app\backend\tests\test_business_rules_subscriptions_payments.py::test_unit_service_day_calculations_and_decimal_precision PASSED [ 44%]
app\backend\tests\test_business_rules_subscriptions_payments.py::test_rule1_end_date_auto_expiry_and_por_vencer_transitions PASSED [ 48%]
app\backend\tests\test_business_rules_subscriptions_payments.py::test_rule6_suspension_extends_end_date_and_rf21_no_duplicate_live_subscription PASSED [ 52%]
app\backend\tests\test_business_rules_subscriptions_payments.py::test_rules_3_and_4_partial_payments_auto_activate_and_void_with_audit PASSED [ 56%]
app\backend\tests\test_business_rules_subscriptions_payments.py::test_rule5_overpayment_advance_payment_and_renewal_credit_application PASSED [ 60%]
app\backend\tests\test_business_rules_subscriptions_payments.py::test_mid_period_plan_change_upgrade_and_downgrade PASSED [ 64%]
app\backend\tests\test_business_rules_subscriptions_payments.py::test_voucher_upload_pdf_receipt_and_morosos_sorting PASSED [ 68%]
app\backend\tests\test_clients_plans.py::test_create_client_full_fields_and_validations PASSED [ 72%]
app\backend\tests\test_clients_plans.py::test_edit_soft_delete_and_client_detail_ficha PASSED [ 76%]
app\backend\tests\test_clients_plans.py::test_search_and_filter_clients_by_status PASSED [ 80%]
app\backend\tests\test_clients_plans.py::test_plans_creation_service_days_price_edit_and_deactivation PASSED [ 84%]
app\backend\tests\test_menus_deliveries_reports_admin.py::test_menus_daily_weekly_copy_and_public_share PASSED [ 88%]
app\backend\tests\test_menus_deliveries_reports_admin.py::test_rule2_daily_deliveries_eligibility_void_removal_and_saturday PASSED [ 92%]
app\backend\tests\test_menus_deliveries_reports_admin.py::test_deliveries_status_transitions_rf38_policies_reorder_and_history PASSED [ 96%]
app\backend\tests\test_menus_deliveries_reports_admin.py::test_notifications_dashboard_reports_exports_business_audit_backups_and_health PASSED [100%]

======================= 25 passed, 2 warnings in 46.15s =======================
```

> **Nota de ejecución:** En la primera corrida inicial de QA se detectó únicamente una aserción de test en `test_auth_security.py` que comparaba una fecha naive de SQLite contra un `datetime` UTC-aware; tras envolverla con `ensure_utc(...)`, la suite completa corrió 25/25 en verde sin ningún fallo en el código de aplicación.

---

## 3. Verificación de las 6 Reglas de Negocio Clave

| # | Regla de Negocio | Pruebas que la verifican | Estado |
|---|---|---|---|
| **1** | Auto-vencimiento de suscripción (`today > end_date` → `vencida`) y transición a `por_vencer` en 0..3 días | `test_rule1_end_date_auto_expiry_and_por_vencer_transitions` | **PASS** |
| **2** | Cliente suspendido, moroso, vencido o inactivo excluido de `GET /api/v1/deliveries/daily` (incl. retiro al anular pago y exclusión de sábado en plan L-V) | `test_rule2_daily_deliveries_eligibility_void_removal_and_saturday` | **PASS** |
| **3** | `pending_balance = agreed_price - sum(applied_amount de pagos no anulados)` con `Decimal(10,2)`, pagos parciales y activación automática (`RF-25`) | `test_unit_service_day_calculations_and_decimal_precision`, `test_rules_3_and_4_partial_payments_auto_activate_and_void_with_audit` | **PASS** |
| **4** | Pago anulado exige `void_reason`, guarda `voided_by`/`voided_at` + auditoría, se excluye de ingresos/saldos y revierte suscripción a `pendiente_pago` (sello `ANULADO` en PDF) | `test_rules_3_and_4_partial_payments_auto_activate_and_void_with_audit` | **PASS** |
| **5** | Sobrepago y pago adelantado acreditan excedente en `client.credit_balance`; renovación (`RF-19`, `RF-29`) aplica saldo a favor automáticamente | `test_rule5_overpayment_advance_payment_and_renewal_credit_application` | **PASS** |
| **6** | Suspensión temporal (`RF-18`) cuenta solo días de servicio (saltando fin de semana) y extiende `end_date` exactamente por esos días hábiles | `test_unit_service_day_calculations_and_decimal_precision`, `test_rule6_suspension_extends_end_date_and_rf21_no_duplicate_live_subscription` | **PASS** |

---

## 4. Matriz de Trazabilidad Completa (`RF-01`..`RF-51` y RNFs)

| Rango / Área | Cobertura verificada | Archivo de prueba | Estado |
|---|---|---|---|
| `RF-01`..`RF-06` (Auth, Sesión 30m, Reset, RBAC, CRUD Usuarios, Lockout 5x `423`) | TC-AUTH-01 a TC-AUTH-08 | `app/backend/tests/test_auth_security.py` | **PASS** |
| `RF-07`..`RF-11` (Clientes, edición, soft-delete, búsqueda/filtros, ficha, validación DNI 8 / cel 9 / unicidad) | TC-CLI-01 a TC-CLI-05 | `app/backend/tests/test_clients_plans.py` | **PASS** |
| `RF-12`..`RF-15` (Planes semanal/quincenal/mensual, L-V/L-S, precio snapshot `RF-14`, activar/desactivar `RF-15`) | TC-PLN-01 a TC-PLN-03 | `app/backend/tests/test_clients_plans.py` | **PASS** |
| `RF-16`..`RF-21` (Suscripciones, `end_date`, 6 estados, suspensión, renovación 1 clic, cambio de plan con prorrateo upgrade/downgrade, sin duplicados `409`) | TC-SUB-01 a TC-SUB-09 | `app/backend/tests/test_business_rules_subscriptions_payments.py` | **PASS** |
| `RF-22`..`RF-29` (Pagos, parciales, voucher PNG/JPEG, activación automática, anulación, recibo PDF, morosos ordenados por atraso, sobrepago y saldo a favor) | TC-PAY-01 a TC-PAY-08 | `app/backend/tests/test_business_rules_subscriptions_payments.py` | **PASS** |
| `RF-30`..`RF-33` (Menú diario, semana 7 días, copiar semana anterior, vista pública sin auth + `wa.me`) | TC-MNU-01 a TC-MNU-04 | `app/backend/tests/test_menus_deliveries_reports_admin.py` | **PASS** |
| `RF-34`..`RF-39` (Lista diaria, estados `entregada`/`no_entregada`/`reprogramada`, ruta/zona, `delivered_at`, política `reponer`/`descontar` idempotente, historial) | TC-DEL-01 a TC-DEL-09 | `app/backend/tests/test_menus_deliveries_reports_admin.py` | **PASS** |
| `RF-40`..`RF-42` (Notificaciones `por_vencer`/`vencida`, links `wa.me/51...` cobranza y renovación) | TC-NOT-01, TC-NOT-02 | `app/backend/tests/test_menus_deliveries_reports_admin.py` | **PASS** |
| `RF-43`..`RF-48` (Dashboard 5 KPIs + 6 meses, reportes pagos/deudas/entregas en JSON, `.xlsx` validado con `openpyxl` y `.pdf` `%PDF`) | TC-RPT-01 a TC-RPT-04 | `app/backend/tests/test_menus_deliveries_reports_admin.py` | **PASS** |
| `RF-49`..`RF-51` (Datos negocio + logo en recibo PDF, auditoría `audit_logs`, backup SQLite manual + descarga) | TC-CFG-01 a TC-CFG-03 | `app/backend/tests/test_menus_deliveries_reports_admin.py` | **PASS** |
| **Seguridad** (bcrypt `$2b$`, SQLi parametrizado, endpoints privados `401`, uploads inválidos/MIME spoof `400`, path traversal backup `400`/`404`) | TC-SEC-01 a TC-SEC-03 | `app/backend/tests/test_auth_security.py` | **PASS** |
| **RNFs** (`/health` `200 OK`, latencias `< 3s`, idioma español + `S/` + `dd/mm/yyyy` + `America/Lima`, SPA responsive con `<meta name="viewport">`) | TC-NFR-01 a TC-NFR-04 | `qa/docker_smoke_test.py` + `app/frontend/index.html` | **PASS** |

---

## 5. Evidencia de Build y Smoke/E2E en Contenedor Docker Real

### 5.1 Docker Build
- **Daemon Docker verificado:** `29.1.2`
- **Comando:** `docker build -t pension-qa:test app/`
- **Resultado:** `Exit code 0` (duración: `3m2s`)
- **Build Frontend dentro de Docker (Stage 1):**
  - `vite v5.4.21 building for production...`
  - `✓ 2201 modules transformed.`
  - `dist/index.html 0.82 kB`, `dist/assets/index-*.css 43.34 kB`, `dist/assets/*.js` compilados sin errores en `12.94s`.
- **Stage 2:** Python 3.12-slim con dependencias instaladas y `/app/static` copiado desde `frontend-builder`.

### 5.2 Smoke & E2E contra Contenedor en Ejecución (`127.0.0.1:18000`)
- **Comando:** `& "app\backend\.venv\Scripts\python.exe" "qa\docker_smoke_test.py"`
- **Salida real:**
```text
[1/4] Starting container pension-qa-smoke from pension-qa:test on port 18000...
[2/4] Waiting for GET /health -> 200 OK...
  OK /health (41.7 ms): {"status": "ok", "database": "connected", "timezone": "America/Lima", "server_time": "13/12/2026 11:39:55", "version": "1.0.0"}
[3/4] Verifying Frontend SPA (/, /menu-hoy) and Public API...
  OK GET / (93.1 ms, 821 bytes HTML)
  OK GET /menu-hoy (200 HTML)
  OK GET /api/v1/public/menu/today (200 JSON, no auth)
[4/4] Running live HTTP E2E flow...
  OK POST /api/v1/auth/login (200)
  OK POST /api/v1/plans -> id=1, days=20
  OK POST /api/v1/clients -> id=1
  OK POST /api/v1/subscriptions -> id=1, end_date=2027-01-01
  OK POST /api/v1/payments -> receipt=REC-000001, status=activa
  OK GET /api/v1/payments/1/receipt -> PDF (5596 bytes)
  OK GET /api/v1/deliveries/daily?date=2026-12-09 (22.7 ms) -> 1 eligible
  OK GET /api/v1/dashboard (26.6 ms) -> monthly_income=240.0, active=1
  OK GET /api/v1/reports/payments?export=xlsx -> XLSX (5463 bytes)
  OK POST /api/v1/backups/run -> pension_backup_20261213_113956.db (217088 bytes)

DOCKER SMOKE & E2E TEST: 100% PASSED
Cleaning up container pension-qa-smoke...
```
- **Limpieza verificada:** `docker ps -a --filter "name=pension-qa-smoke"` retornó vacío (contenedor temporal eliminado).

---

## 6. Conclusión Gate 2

Todas las condiciones de **Gate 2** han sido verificadas con evidencia real y reproducible:
1. `25 passed, 0 failed, 0 skipped` en `app/backend/tests/`.
2. `docker build -t pension-qa:test app/` exitoso (`exit code 0`).
3. Contenedor Docker verificado en vivo (`/health` `200 OK` en `41.7 ms`, SPA `/` `200 OK` en `93.1 ms`, flujo E2E completo aprobado).

**Estado final:** **GATE 2 APROBADO — LISTO PARA DESPLIEGUE EN AWS EC2.**
