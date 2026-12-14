# Plan Maestro de Pruebas y Harness QA — TicketWave v2

Este plan define la estrategia determinista de verificación ejecutada por `harness/run_harness.py` (Gate 1, Gate 2 local/CI y Gate 3 remoto en Amazon EKS), garantizando cobertura del **100% de los 31 Requisitos Funcionales (`RF-01`..`RF-31`)**, los **6 Requisitos No Funcionales (`RNF-01`..`RNF-06`)** y las **7 Reglas de Negocio Clave**.

---

## 1. Pirámide de Pruebas en el Harness Determinista

1. **Verificación Estática y de Contratos (`check_openapi.py`, `check_boundaries.py`, `check_secrets.py`, `check_tasks.py`):**
   - Conformidad 100% entre `specs/01-services/<svc>/openapi.yaml` y las rutas vivas de cada FastAPI app (`--compare-code`).
   - Aislamiento estricto: cero imports entre microservicios, cero referencias a BD ajena, `USER` no-root en todos los `Dockerfile`.
   - Escaneo de secretos: 0 claves AWS, 0 private keys, 0 `JWT_SECRET_KEY` hardcodeados.
2. **Pruebas Unitarias Aisladas por Microservicio (`pytest` con SQLite `:memory:`):**
   - `services/auth-service/tests/`: cubre `RF-01`, `RF-02`, `RF-03`, `RF-04`, `RF-05`, `RF-06`, `RF-07`, `RF-08`.
   - `services/events-service/tests/`: cubre `RF-09`, `RF-10`, `RF-11`, `RF-12`, `RF-13`, `RF-14` + reserva/confirmación/liberación atómica de aforo y transición automática a `agotado`.
   - `services/tickets-service/tests/`: cubre `RF-15`, `RF-16`, `RF-17`, `RF-18`, `RF-19`, `RF-20`, `RF-21`, `RF-22` (mockeando respuestas HTTP inter-servicio con `respx`/`monkeypatch` para pruebas unitarias rápidas).
   - `services/payments-analytics-service/tests/`: cubre `RF-23`, `RF-24`, `RF-25`, `RF-26`, `RF-27`, `RF-28`, `RF-29`, `RF-30`, `RF-31` (mockeando `tickets-service`/`events-service`/`auth-service`).
   - `services/frontend/`: `npm run build` exitoso sin errores de compilación ni rutas rotas.
3. **Pruebas de Integración Multi-Servicio y E2E (`docker-compose.yml` + `harness/e2e_smoke.py`):**
   - Levanta PostgreSQL 16 (4 BDs aisladas) + 4 microservicios + Frontend + Gateway Nginx en `http://localhost:8080`.
   - Ejecuta los escenarios definidos en `specs/02-qa/ACCEPTANCE_TESTS.yaml` contra el Gateway real.
4. **Verificación Remota en Producción (Gate 3 — Amazon EKS):**
   - `kubectl rollout status` en verde para todos los Deployments y StatefulSet PostgreSQL.
   - `GET <URL>/api/<svc>/healthz` y `/readyz` → `200 OK` en los 4 microservicios + `GET <URL>/` → `200 OK`.
   - Ejecución de `harness/e2e_smoke.py --base-url <URL>` contra el Load Balancer real de EKS.

---

## 2. Matriz de Cobertura Funcional (`RF-01` .. `RF-31`)

| Módulo | RFs Cubiertos | Casos de Prueba Verificables | Nivel |
| :--- | :--- | :--- | :--- |
| **Identidad (`auth-service`)** | `RF-01`, `RF-02`, `RF-03`, `RF-04`, `RF-05`, `RF-06`, `RF-07`, `RF-08` | Registro comprador válido; rechazo DNI != 8 dígitos, celular != 9 dígitos y duplicados (`409`); login exitoso; logout con revocación real (`401` posterior); expiración por inactividad > 30 min (`401`); forgot/reset password de un solo uso (segundo uso falla `400`); 5 fallos consecutivos → `423 Locked` 15 min; admin crea/edita/desactiva/desbloquea usuarios; auditoría transversal filtrable en `/api/auth/audit-logs`. | Unit + E2E |
| **Eventos (`events-service`)** | `RF-09`, `RF-10`, `RF-11`, `RF-12`, `RF-13`, `RF-14` | Crear evento con portada validada por magic bytes; crear múltiples zonas (`VIP`, `General`); publicar evento; catálogo público sin login con búsqueda/filtros y `share_path` (sin WhatsApp); edición de precio de zona sin alterar órdenes ya creadas; bloqueo `409` al intentar eliminar evento con entradas vendidas/reservadas; transición automática a `agotado` cuando disponibilidad llega a 0 y regreso a `publicado` al liberarse cupos. | Unit + E2E |
| **Órdenes y Tickets QR (`tickets-service`)** | `RF-15`, `RF-16`, `RF-17`, `RF-18`, `RF-19`, `RF-20`, `RF-21`, `RF-22` | Crear orden respetando `max_per_order` y aforo; reserva atómica 15 min (cero sobreventa bajo peticiones concurrentes); expiración de orden >15 min y cancelación liberando cupos en `events-service`; emisión automática de tickets únicos + QR al confirmar pago; descarga de imagen QR PNG y PDF válido (`%PDF-`) con QR escaneable; "Mis Entradas" con aislamiento por propietario (`403` a orden/ticket ajeno); check-in en puerta (`200 VALIDO`, segundo escaneo `409 YA_USADO` con hora del primer ingreso, `409 REEMBOLSADO`, `404 INVALIDO`); panel de asistencia en vivo por zona. | Unit + E2E |
| **Pagos y Analítica (`payments-analytics-service`)** | `RF-23`, `RF-24`, `RF-25`, `RF-26`, `RF-27`, `RF-28`, `RF-29`, `RF-30`, `RF-31` | Pago exacto (`yape`, `plin`, `tarjeta`, `transferencia`) rechazando monto inexacto (`400`); carga de voucher PNG/JPEG/WEBP rechazando falsos `.exe`/texto (`400`); descarga de boleta PDF (`%PDF-`); cupones (% y monto fijo, vigencia y límite de usos); reembolso solo por `admin` con motivo obligatorio (`422` si vacío), auditoría, invalidación de QR y liberación de aforo (salvo evento `finalizado`); KPIs de dashboard excluyendo reembolsos de ingresos netos; gráfico 6 meses exactos; exportación real Excel (`.xlsx` válido parseable por `openpyxl`) y PDF; configuración comercial y logo usados en PDFs. | Unit + E2E |

---

## 3. Verificación de las 7 Reglas de Negocio Clave

1. **Regla 1 — Cero sobreventa (atomicidad de aforo):** Zona con aforo `2`. Orden A reserva `2` entradas → disponible pasa a `0` y el evento cambia automáticamente a `agotado`. Orden B simultánea o posterior para `1` entrada falla con `409 Conflict`.
2. **Regla 2 — QR de un solo uso (anti-reingreso):** Validador escanea ticket `emitido` → `200 OK` (`VALIDO`, pasa a `usado`). Segundo escaneo del mismo QR → `409 Conflict` (`RECHAZADO`, `YA_USADO`) incluyendo fecha/hora `dd/mm/yyyy HH:MM:SS` del primer ingreso.
3. **Regla 3 — Rechazo de tickets inválidos en puerta:** Tras reembolsar una orden, su ticket pasa a `reembolsado`; intentar check-in en puerta retorna `409 Conflict` (`RECHAZADO`, `REEMBOLSADO`). Código inexistente retorna `404` (`INVALIDO`).
4. **Regla 4 — Expiración y liberación de reservas:** Orden `pendiente_pago` cancelada (`cancelada`) o vencida tras 15 min (`expirada`) libera inmediatamente los cupos en `events-service` y restaura el evento de `agotado` a `publicado`.
5. **Regla 5 — Integridad financiera en reembolsos:** Reembolso sin motivo retorna `422`. Reembolso con motivo válido invalida QR, devuelve aforo (si evento no `finalizado`), registra auditoría en `auth-service` y resta el monto de `net_revenue_total` / `tickets_sold` en dashboard y reportes (incrementando `refunds_total_amount`).
6. **Regla 6 — Inmutabilidad de órdenes y protección de historial:** Editar el precio de una zona de `S/ 100.00` a `S/ 180.00` no altera `unit_price` ni `total_amount` de órdenes/tickets ya emitidos; intentar `DELETE /api/events/{id}` con entradas vendidas retorna `409 Conflict`.
7. **Regla 7 — Seguridad y aislamiento RBAC:** `validador` recibe `403` al intentar crear evento (`POST /api/events`) o reembolsar pago (`POST /api/payments/{id}/refund`); `comprador B` recibe `403` al intentar leer orden o PDF de `comprador A`; 5 logins fallidos consecutivos bloquean la cuenta devolviendo `423 Locked`; logout revoca el JWT en los 4 servicios (`401`).

---

## 4. Verificación de Requisitos No Funcionales (`RNF-01` .. `RNF-06`)

- **RNF-01 (Arquitectura Microservicios):** `check_boundaries.py` PASS + `check_openapi.py --compare-code` PASS.
- **RNF-02 (Responsive mobile-first):** Build Vite sin errores + layout mobile-first verificado en catálogo, "Mis Entradas" y `/validador`.
- **RNF-03 (Rendimiento < 2s):** Medición de latencia en `e2e_smoke.py` para catálogo público y `POST /api/tickets/checkin` (`< 2000 ms`).
- **RNF-04 (Seguridad):** Tests de `bcrypt`, JWT/inactividad 30 min, `423`, RBAC, magic bytes en uploads, bloqueo de `/internal/*` desde el Gateway (`403`) y `check_secrets.py` PASS.
- **RNF-05 (Observabilidad K8s):** Todos los servicios responden `200 OK` en `/healthz`, `/readyz`, `/api/<svc>/healthz` y `/api/<svc>/readyz` y emiten logs JSON con `X-Request-ID`.
- **RNF-06 (Idioma y formato Perú):** Mensajes en español, moneda `S/`, fechas `dd/mm/yyyy` y zona horaria `America/Lima` validados en respuestas y PDFs.
