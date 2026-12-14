# Especificación de Microservicio — `payments-analytics-service`

**Bounded Context:** Pagos, Vouchers, Boletas PDF, Cupones, Reembolsos, Dashboard Ejecutivo, Reportes y Configuración Comercial  
**Prefijo Público:** `/api/payments/*`  
**Base de Datos Exclusiva:** `payments_db`  
**Requisitos Funcionales Cubiertos:** `RF-23`, `RF-24`, `RF-25`, `RF-26`, `RF-27`, `RF-28`, `RF-29`, `RF-30`, `RF-31`

---

## 1. Responsabilidades de Dominio

1. **Registro y Confirmación de Pagos (`RF-23`, `RF-24`, `RF-25`):**
   - `POST /api/payments` (roles: `comprador` para sus propias órdenes, `organizador`, `admin`; `validador` recibe `403`).
   - Payload: `{ "order_id": int, "payment_method": "yape"|"plin"|"tarjeta"|"transferencia", "operation_number": str, "amount": Decimal, "coupon_code": str | null }`.
   - Flujo transaccional:
     1. Consulta `GET /api/tickets/internal/orders/{order_id}` en `tickets-service`.
     2. Verifica que la orden exista (`404` si no), esté en `status == 'pendiente_pago'` (`409` si ya pagada/cancelada/expirada) y que si el actor es `comprador`, `order.buyer_user_id == current_user.id` (`403` en caso contrario).
     3. Calcula el monto final esperado:
        - Si se envía un `coupon_code` (o la orden ya trae uno), valida vigencia (`valid_from <= now <= valid_until`), `is_active == True`, `event_id` (si el cupón es específico de evento) y `current_uses < max_uses`.
        - Calcula `discount_amount`: si `percentage`, `round(subtotal * discount_value / 100, 2)`; si `fixed`, `min(subtotal, discount_value)`.
        - `expected_amount = subtotal - discount_amount`.
     4. Verifica **monto exacto** (`Decimal(str(amount)) == expected_amount`, con tolerancia `0.00`). Si difiere, retorna **`400 Bad Request`** (`"El monto ingresado no coincide con el total exacto de la orden"`).
     5. Si hubo cupón, incrementa `coupons.current_uses += 1` de forma atómica (`WHERE id = :cid AND current_uses < max_uses`; si `rowcount == 0`, retorna `409 Conflict`).
     6. Inserta fila en `payments_db.payments` con `status = 'confirmado'`, `receipt_number = 'B001-<id:06d>'` y snapshots de orden (`event_id`, `organizer_id`, `event_title`, `zone_name`, `quantity`, `buyer_user_id`, `buyer_name`, `buyer_email`).
     7. Invoca `POST /api/tickets/internal/orders/{order_id}/confirm-payment` en `tickets-service` para emitir los tickets individuales con QR. Si `tickets-service` retorna error (ej. orden expirada justo en ese segundo), revierte el pago y el uso del cupón, propagando `409 Conflict`.
     8. Registra auditoría `PAYMENT_CONFIRMED` en `auth-service` y retorna **`201 Created`** con `{payment, tickets}`.
   - **Adjuntar Comprobante (`RF-24`):**
     - `POST /api/payments/{payment_id}/voucher`: permite a propietario o `admin` subir imagen PNG/JPEG/WEBP (validada por magic bytes, máx. 5 MB) especialmente para pagos manuales (`yape`, `plin`, `transferencia`). Guarda archivo en `UPLOAD_DIR` y expone `GET /api/payments/media/{filename}`.
   - **Boleta / Comprobante PDF (`RF-25`):**
     - `GET /api/payments/{payment_id}/receipt/pdf`: accesible para comprador propietario, `admin` u `organizador` del evento. Genera PDF (`reportlab`) con datos de `platform_settings` (nombre comercial, RUC opcional, logo si existe, teléfono, dirección), número de boleta, fecha en `dd/mm/yyyy HH:MM` (`America/Lima`), comprador, detalle del evento/zona/cantidad, subtotal, descuento, total en `S/`, método y número de operación.
2. **Reembolsos con Integridad Financiera (`RF-26` — Regla de Negocio 5):**
   - `POST /api/payments/{payment_id}/refund` (**solo `admin`**; `organizador`, `validador` y `comprador` reciben `403`).
   - Payload obligatorio: `{ "reason": str }` (mínimo 5 caracteres no vacíos; si falta o está en blanco, retorna **`422 Unprocessable Entity`**).
   - Valida que `payment.status == 'confirmado'` (si ya está `reembolsado`, retorna `409 Conflict`).
   - Invoca `POST /api/tickets/internal/orders/{order_id}/refund` en `tickets-service` (que cambia orden a `reembolsada`, invalida todos los tickets QR y libera aforo en `events-service` si el evento no ha finalizado).
   - Actualiza `payment.status = 'reembolsado'` e inserta registro en `payments_db.refunds` con `reason`, `amount`, `refunded_by_user_id`, `refunded_by_name`, `refunded_at`.
   - Registra auditoría `PAYMENT_REFUNDED` en `auth-service` incluyendo el motivo.
   - **Regla financiera crítica:** Todo pago en estado `reembolsado` queda estrictamente **excluido** de los ingresos netos y conteos de entradas vendidas en KPIs, gráficos y reportes de ventas.
3. **Cupones / Códigos Promocionales (`RF-27`):**
   - CRUD para `admin` y `organizador` (`GET/POST /api/payments/coupons`, `PATCH /api/payments/coupons/{coupon_id}`).
   - `code` normalizado a mayúsculas sin espacios, único en `coupons`.
   - `discount_type`: `percentage` (`1..100`) o `fixed` (`> 0`).
   - `valid_from < valid_until`, `max_uses >= 1`.
   - `POST /api/payments/coupons/validate` (autenticado) y `POST /api/payments/internal/coupons/preview` (`X-Internal-Token`) evalúan validez y calculan `{valid, discount_amount, final_amount}` sin mutar órdenes pagadas ni consumir usos anticipadamente.
4. **Dashboard Ejecutivo y Gráficos 6 Meses (`RF-28`, `RF-29`):**
   - `GET /api/payments/dashboard/kpis` (`admin` global; `organizador` filtrado a sus eventos):
     - `net_revenue_total` (`Decimal`): suma de `amount` donde `status == 'confirmado'`.
     - `net_revenue_month`: suma de `amount` confirmados en el mes calendario actual (`America/Lima`).
     - `tickets_sold`: suma de `quantity` donde `status == 'confirmado'`.
     - `refunds_total_amount` y `refunds_count`: suma y conteo de pagos `reembolsado`.
     - Consulta `GET /api/events/internal/summary` en `events-service` para `active_events_count` y `average_occupancy_pct`.
   - `GET /api/payments/dashboard/charts` (`admin` / `organizador`):
     - `monthly_last_6_months`: siempre devuelve exactamente **6 puntos ordenados cronológicamente** (incluyendo meses en `0.00` si no hubo ventas), con `year_month` (`YYYY-MM`), `month_label` (español, ej. `Dic 2026`), `net_revenue` y `tickets_sold` (excluyendo reembolsos).
     - `by_event`: comparativa de ingresos netos y entradas vendidas por evento.
     - `by_payment_method`: comparativa por método (`yape`, `plin`, `tarjeta`, `transferencia`).
5. **Reportes Filtrables y Exportación Excel / PDF (`RF-30`):**
   - Filtros comunes: `report_type` (`sales` | `attendance` | `refunds`, default `sales`), `event_id`, `date_from`, `date_to`, `payment_method`.
   - Para `report_type == 'attendance'`, consulta `GET /api/tickets/internal/attendance-report` en `tickets-service`.
   - `GET /api/payments/reports/sales`: retorna JSON paginable/resumen + filas para vista previa en pantalla.
   - `GET /api/payments/reports/export/excel`: genera archivo `.xlsx` válido (`openpyxl`) con encabezados formateados, montos `S/` y fechas `dd/mm/yyyy`.
   - `GET /api/payments/reports/export/pdf`: genera documento PDF (`reportlab`) con branding de `platform_settings`, tabla resumen y totales netos.
6. **Configuración de Plataforma / Productora (`RF-31`):**
   - Tabla singleton (`id = 1`) en `platform_settings` inicializada automáticamente al arrancar con valores por defecto (`business_name = "TicketWave Perú"`, `ruc = "20601234567"`, `phone = "999888777"`, `address = "Av. Javier Prado Este 1234, Lima"`, `support_email = "soporte@ticketwave.pe"`).
   - `GET /api/payments/settings` (público) y `GET /api/payments/internal/settings` (`X-Internal-Token`).
   - `PUT /api/payments/settings` y `POST /api/payments/settings/logo` (solo `admin`; logo validado con magic bytes PNG/JPEG/WEBP).

---

## 2. Llamadas Salientes

- `auth-service`: `/api/auth/internal/sessions/validate`, `/api/auth/internal/audit-logs`.
- `tickets-service`: `/api/tickets/internal/orders/{order_id}`, `/confirm-payment`, `/refund`, `/attendance-report`.
- `events-service`: `/api/events/internal/summary`.
