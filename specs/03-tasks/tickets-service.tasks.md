# Tareas — `tickets-service` (`services/tickets-service/`)

**Contrato:** `specs/01-services/tickets-service/{SPEC.md, DATA_MODEL.md, openapi.yaml}`  
**Base de Datos:** `tickets_db`

- [x] Crear estructura Golden Template en `services/tickets-service/` (`Dockerfile` con usuario no-root `appuser`, `requirements.txt`, `app/main.py`, `app/config.py`, `app/database.py`)
- [x] Implementar sondas `/healthz`, `/readyz`, `/api/tickets/healthz`, `/api/tickets/readyz` y middleware de logs JSON estructurados con `X-Request-ID`
- [x] Implementar modelos SQLAlchemy en `tickets_db` (`orders`, `tickets`, `checkin_logs`) con snapshots inmutables de evento/zona/precio (`RF-12`) e índices en `qr_payload` y `(status, expires_at)`
- [x] Implementar dependencia de autenticación JWT + validación remota de sesión con `auth-service` y cliente HTTP interno hacia `events-service`, `payments-analytics-service` y `auth-service`
- [x] Implementar `POST /api/tickets/orders` con reserva atómica en `events-service`, expiración de 15 min (`pendiente_pago`), preview opcional de cupón y compensación ante errores (`RF-15`, `RF-16`)
- [x] Implementar expiración automática (`POST /api/tickets/orders/expire-stale` + lazy-expire) y cancelación (`POST /api/tickets/orders/{order_id}/cancel`) liberando cupos en `events-service` (`RF-17`)
- [x] Implementar endpoints internos (`GET /internal/orders/{id}`, `POST /internal/orders/{id}/confirm-payment`, `POST /internal/orders/{id}/refund`, `GET /internal/attendance-report`) emitiendo tickets con código único `TW-...` + QR y manejando invalidación + devolución de aforo (`RF-18`, `RF-26`)
- [x] Implementar portal "Mis Entradas" (`GET /api/tickets/orders/my`, `GET /api/tickets/my`, `GET /api/tickets/orders/{id}`, `GET /api/tickets/{id}`) con aislamiento estricto de propietario (`403`), imagen QR PNG (`/qr`) y descarga de ticket PDF con QR escaneable y branding (`/pdf`) (`RF-19`, `RF-20`)
- [x] Implementar validación/check-in atómico en puerta (`POST /api/tickets/checkin` solo `validador`/`admin` con rechazo `409` en `YA_USADO`/`REEMBOLSADO`/`CANCELADO`/`OTRO_EVENTO` y `404` en `INVALIDO`) y panel de asistencia en vivo (`GET /api/tickets/events/{event_id}/attendance`) (`RF-21`, `RF-22`)
- [x] Crear suite `pytest` completa en `services/tickets-service/tests/` cubriendo `RF-15`..`RF-22` y Reglas de Negocio 1, 2, 3, 4 y 6; verificar 100% PASS + conformidad OpenAPI
