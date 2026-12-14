# Tareas — `payments-analytics-service` (`services/payments-analytics-service/`)

**Contrato:** `specs/01-services/payments-analytics-service/{SPEC.md, DATA_MODEL.md, openapi.yaml}`  
**Base de Datos:** `payments_db`

- [x] Crear estructura Golden Template en `services/payments-analytics-service/` (`Dockerfile` con usuario no-root `appuser`, `requirements.txt`, `app/main.py`, `app/config.py`, `app/database.py`)
- [x] Implementar sondas `/healthz`, `/readyz`, `/api/payments/healthz`, `/api/payments/readyz` y middleware de logs JSON estructurados con `X-Request-ID`
- [x] Implementar modelos SQLAlchemy en `payments_db` (`payments`, `refunds`, `coupons`, `platform_settings`) con `NUMERIC(10,2)` y seed idempotente de `platform_settings`
- [x] Implementar dependencia de autenticación JWT + validación remota de sesión con `auth-service` y cliente HTTP interno hacia `tickets-service`, `events-service` y `auth-service`
- [x] Implementar `POST /api/payments` (métodos `yape`, `plin`, `tarjeta`, `transferencia`, monto exacto, cupón, llamada a `tickets-service` `/confirm-payment` y auditoría) y consulta `GET /api/payments*` (`RF-23`)
- [x] Implementar carga de comprobante con validación de magic bytes PNG/JPEG/WEBP (`POST /api/payments/{payment_id}/voucher`, `GET /api/payments/media/{filename}`) y boleta de compra PDF (`GET /api/payments/{payment_id}/receipt/pdf`) (`RF-24`, `RF-25`)
- [x] Implementar reembolso solo por `admin` (`POST /api/payments/{payment_id}/refund`) con motivo obligatorio (`422`), auditoría en `auth-service`, llamada a `tickets-service` `/refund` y exclusión financiera de ingresos netos (`RF-26`)
- [x] Implementar CRUD y validación de cupones (`GET/POST /api/payments/coupons`, `PATCH /api/payments/coupons/{id}`, `POST /api/payments/coupons/validate`, `POST /api/payments/internal/coupons/preview`) (`RF-27`)
- [x] Implementar Dashboard KPIs (`/dashboard/kpis`) y Gráficos de 6 meses + comparativas (`/dashboard/charts`), excluyendo reembolsos de ingresos netos (`RF-28`, `RF-29`)
- [x] Implementar reportes filtrables (ventas, asistentes, reembolsos) en JSON, Excel `.xlsx` (`openpyxl`) y PDF (`reportlab`), además de configuración comercial + logo (`/settings`, `/settings/logo`, `/internal/settings`) (`RF-30`, `RF-31`)
- [x] Crear suite `pytest` completa en `services/payments-analytics-service/tests/` cubriendo `RF-23`..`RF-31` y Regla de Negocio 5; verificar 100% PASS + conformidad OpenAPI
