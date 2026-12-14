# Reporte de QA y Harness Engineering — TicketWave v2 (Gate 2)

- **Rama:** `feat/v2-microservices-eks`
- **Fecha de ejecución:** `14/12/2026 15:39 (America/Lima)`
- **Motor Docker:** `29.1.2` (`docker compose up -d --build` → 7/7 contenedores activos y saludables; limpieza verificada con `docker compose down -v`)
- **Comando maestro ejecutado:** `.venv\Scripts\python.exe harness\run_harness.py --mode full --json-out qa/harness_result.json`
- **Resultado global Gate 2:** **`PASS` (código de salida `0`, 8/8 compuertas en verde, 0 iteraciones de auto-reparación requeridas)**
- **Evidencia JSON estructurada:** `qa/harness_result.json`

---

## 1. Resumen Ejecutivo del Harness Determinista (`mode=full`)

| Compuerta (`run_harness.py`) | Estado | Evidencia Real |
| :--- | :---: | :--- |
| `preflight` | **PASS** | 0 archivos base faltantes (`funcionalidades.md`, `AGENTS.md`, `services/_template/*`) |
| `secrets` | **PASS** | `0` hallazgos de secretos/credenciales hardcodeados en todo el repositorio |
| `rf_traceability` | **PASS** | `31/31` Requisitos Funcionales (`RF-01`..`RF-31`) trazados en `DOMAINS_AND_BOUNDARIES.md` y `TEST_PLAN.md` |
| `openapi` (`--compare-code`) | **PASS** | 100% conformidad contrato OpenAPI 3.1 ↔ FastAPI real: `87` operaciones totales (`auth=19`, `events=23`, `tickets=20`, `payments=25`) |
| `tasks` | **PASS** | Checklists `specs/03-tasks/*.tasks.md` auditados sin errores estructurales |
| `boundaries` | **PASS** | 4/4 microservicios aislados: 0 imports cruzados, 0 referencias a BD ajena, `USER` no-root en todos los `Dockerfile` |
| `unit_tests` | **PASS** | **97/97 pruebas unitarias `pytest` aprobadas** (4/4 microservicios) |
| `e2e` (`harness/e2e_smoke.py`) | **PASS** | **10/10 bloques E2E aprobados** sobre stack real Docker Compose (y re-ejecución idempotente `10/10 PASS` sobre BD no vacía) |

---

## 2. Pruebas Unitarias por Microservicio (`pytest`)

| Microservicio | Base de Datos Propia | Operaciones OpenAPI | Resultado `pytest` | Estado |
| :--- | :--- | :---: | :--- | :---: |
| `auth-service` | `auth_db` | 19 | `34 passed, 2 warnings in 3.99s` | **PASS** |
| `events-service` | `events_db` | 23 | `22 passed, 2 warnings in 2.66s` | **PASS** |
| `tickets-service` | `tickets_db` | 20 | `24 passed, 2 warnings in 3.89s` | **PASS** |
| `payments-analytics-service` | `payments_db` | 25 | `17 passed, 2 warnings in 3.07s` | **PASS** |
| **Total Backend** | **4 BDs aisladas** | **87** | **97 passed (0 failed)** | **PASS** |

---

## 3. Salud del Stack Multi-Contenedor (`docker compose ps`)

Todos los servicios levantaron sobre PostgreSQL 16 Alpine multi-BD (`auth_db`, `events_db`, `tickets_db`, `payments_db`) y Gateway Nginx unificado (`http://127.0.0.1:8080`):

| Contenedor | Servicio | Imagen | Puerto | Estado Healthcheck |
| :--- | :--- | :--- | :--- | :--- |
| `challenge-postgres-1` | `postgres` | `postgres:16-alpine` | `5432/tcp` | `Up (healthy)` |
| `challenge-auth-service-1` | `auth-service` | `challenge-auth-service` | `8000/tcp` | `Up (healthy)` |
| `challenge-events-service-1` | `events-service` | `challenge-events-service` | `8000/tcp` | `Up (healthy)` |
| `challenge-tickets-service-1` | `tickets-service` | `challenge-tickets-service` | `8000/tcp` | `Up (healthy)` |
| `challenge-payments-analytics-service-1` | `payments-analytics-service` | `challenge-payments-analytics-service` | `8000/tcp` | `Up (healthy)` |
| `challenge-frontend-1` | `frontend` | `challenge-frontend` | `80/tcp` | `Up (healthy)` |
| `challenge-gateway-1` | `gateway` | `nginx:1.27-alpine` | `0.0.0.0:8080->80/tcp` | `Up` (proxy unificado + bloqueo `/internal/*`) |

---

## 4. Rendimiento y Cumplimiento de SLO (`RNF-03` < 2000 ms)

| Endpoint verificado vía Gateway | Corrida 1 (Harness `mode=full`) | Corrida 2 (Idempotencia BD no vacía) | SLO (`RNF-03`) | Estado |
| :--- | :---: | :---: | :---: | :---: |
| `GET /` (Frontend SPA) | `13.63 ms` | `11.48 ms` | `< 2000 ms` | **PASS** |
| `GET /api/events/public` (Catálogo público sin login) | `16.25 ms` | `68.23 ms` | `< 2000 ms` | **PASS** |
| `POST /api/tickets/checkin` (Check-in QR en puerta) | `86.84 ms` | `329.34 ms` | `< 2000 ms` | **PASS** |

---

## 5. Verificación de las 7 Reglas de Negocio Clave (`BR-01` .. `BR-07`)

| Regla | Descripción | Evidencia E2E Multi-Servicio (`harness/e2e_smoke.py`) | Estado |
| :--- | :--- | :--- | :---: |
| **BR-01** | Cero sobreventa y transición automática a `agotado` | Comprador A reserva 2/2 en Zona A → disponible `0`; Comprador B intenta 1 en Zona A → `409 Conflict`; Comprador B reserva 3/3 en Zona B → evento cambia automáticamente a `agotado`. | **PASS** |
| **BR-02** | QR de un solo uso (anti-reingreso) y asistencia en vivo | Primer check-in del `validador` → `200 OK` (`VALIDO`, `usado`, `86.84 ms`); segundo escaneo del mismo QR → `409 Conflict` (`RECHAZADO`, `YA_USADO`) con hora exacta (`14/12/2026 15:39:02`); panel `/attendance` muestra `1/4` exactos. | **PASS** |
| **BR-03** | Rechazo de tickets inválidos y reembolsados en puerta | QR inexistente → `404` (`INVALIDO`); tras reembolsar orden de Zona B, el escaneo del QR emitido previamente retorna `409 Conflict` (`RECHAZADO`, `REEMBOLSADO`). | **PASS** |
| **BR-04** | Expiración y cancelación liberan cupos y restauran `publicado` | Comprador B cancela orden `pendiente_pago` en Zona B → orden `cancelada`, Zona B vuelve a `3/3` en `events-service` y el evento se restaura de `agotado` a `publicado` (expiración >15 min verificada además en unit tests de `tickets-service`). | **PASS** |
| **BR-05** | Integridad financiera de reembolsos, dashboard, reportes y auditoría | Reembolso sin motivo → `422`; reembolso con motivo obligatorio → `200`, `capacity_released=true`, orden `reembolsada`, 2 tickets `reembolsado`, Zona B restaurada a `3/3`, `net_revenue_total` descontó exactamente `S/ 80.00`, `refunds_count +1`, `tickets_sold -2`, serie 6 meses (`len=6`), `.xlsx` (`PK`) y `.pdf` (`%PDF-`) válidos, auditoría `PAYMENT_REFUNDED` registrada en `auth-service`. | **PASS** |
| **BR-06** | Inmutabilidad de precios y protección contra borrado de eventos | Organizador actualiza precio de Zona A de `S/ 100.00` a `S/ 150.00` → orden pagada previa conserva `unit_price=100.00` y `total_amount=200.00`; `DELETE /api/events/{id}` con entradas vendidas retorna `409 Conflict`. | **PASS** |
| **BR-07** | Seguridad RBAC, aislamiento de compradores, bloqueo `423` y revocación remota | 4 intentos fallidos (`401`) + 5to intento (`423 Locked`), login bloqueado incluso con clave correcta (`423`), desbloqueo admin (`200`) restaura acceso; `validador`/`comprador` bloqueados (`403`) en rutas restringidas; Comprador B bloqueado (`403`) sobre orden/ticket/PDF/pago de Comprador A; `POST /api/auth/logout` revoca JWT y los 4 microservicios devuelven `401`. | **PASS** |

---

## 6. Matriz de Cobertura Funcional (`RF-01` .. `RF-31`) y RNFs (`RNF-01` .. `RNF-06`)

| Dominio | RFs Cubiertos | Verificación Unit + E2E | Estado |
| :--- | :--- | :--- | :---: |
| **Identidad y Seguridad (`auth-service`)** | `RF-01`, `RF-02`, `RF-03`, `RF-04`, `RF-05`, `RF-06`, `RF-07`, `RF-08` | 34 unit tests + E2E registro/login/logout revocado cross-service/bloqueo `423`/unlock admin/RBAC/auditoría transversal de los 4 servicios (`auth-service`, `events-service`, `tickets-service`, `payments-analytics-service`). | **PASS** |
| **Eventos y Aforo (`events-service`)** | `RF-09`, `RF-10`, `RF-11`, `RF-12`, `RF-13`, `RF-14` | 22 unit tests + E2E creación borrador, publicación, catálogo público sin login con `share_path` (0 referencias a WhatsApp), cambio de precio inmutable, bloqueo `409` de borrado, transición automática `publicado ↔ agotado`. | **PASS** |
| **Órdenes, Tickets QR y Check-In (`tickets-service`)** | `RF-15`, `RF-16`, `RF-17`, `RF-18`, `RF-19`, `RF-20`, `RF-21`, `RF-22` | 24 unit tests + E2E reserva atómica anti-sobreventa, cancelación con liberación inmediata, emisión QR tras pago exacto, descarga PNG (`\x89PNG`) y PDF (`%PDF-`), aislamiento de órdenes/tickets por propietario, check-in único (`VALIDO` / `YA_USADO` / `REEMBOLSADO` / `INVALIDO`) y panel de asistencia en vivo. | **PASS** |
| **Pagos, Cupones, Dashboard y Reportes (`payments-analytics-service`)** | `RF-23`, `RF-24`, `RF-25`, `RF-26`, `RF-27`, `RF-28`, `RF-29`, `RF-30`, `RF-31` | 17 unit tests + E2E cupón porcentual (`-20%`), rechazo de monto inexacto (`400`), pagos exactos `yape`/`plin`, validación magic bytes en voucher (`400` inválido / `200` PNG válido), boleta PDF (`%PDF-`), reembolso admin, KPIs netos, gráfico 6 meses, exportación real `.xlsx` (`PK`) y `.pdf` (`%PDF-`), configuración comercial persistida. | **PASS** |
| **Requisitos No Funcionales y Gateway** | `RNF-01`, `RNF-02`, `RNF-03`, `RNF-04`, `RNF-05`, `RNF-06` | `boundaries` + `openapi` PASS; Frontend SPA servido vía Gateway Nginx (`200 OK`, `<div id="root">`, build Vite 0 errores); latencias `< 330 ms` (`< 2000 ms`); `/api/*/internal/*` bloqueados con `403` en Nginx; `/api/<svc>/healthz` y `/readyz` (`database=connected`, `timezone=America/Lima`) `200 OK` en los 4 servicios. | **PASS** |

---

## 7. Reutilización en CI/CD y Gate 3 (Amazon EKS)

- `harness/e2e_smoke.py` acepta `--base-url` y variable de entorno `E2E_BASE_URL` (por defecto `http://127.0.0.1:8080`).
- Usa identificadores únicos por ejecución (emails, DNIs de 8 dígitos, celulares de 9 dígitos, códigos de cupón y números de operación) y restaura `PlatformSettings` al terminar, demostrado al pasar `10/10` en una **segunda corrida consecutiva** sobre la misma base de datos no vacía (`E2E_SECOND_RUN_EXIT=0`).
- Limpieza post-ejecución verificada: `docker compose down -v` dejó `0` contenedores y `0` volúmenes temporales pendientes.
