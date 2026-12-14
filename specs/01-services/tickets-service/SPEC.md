# Especificación de Microservicio — `tickets-service`

**Bounded Context:** Órdenes de Compra, Reservas Temporales (15 min), Emisión de Tickets PDF/QR y Control de Acceso (Check-In)  
**Prefijo Público:** `/api/tickets/*`  
**Base de Datos Exclusiva:** `tickets_db`  
**Requisitos Funcionales Cubiertos:** `RF-15`, `RF-16`, `RF-17`, `RF-18`, `RF-19`, `RF-20`, `RF-21`, `RF-22`

---

## 1. Responsabilidades de Dominio

1. **Creación de Órdenes y Reserva Atómica por 15 Minutos (`RF-15`, `RF-16`):**
   - `POST /api/tickets/orders` (roles: `comprador`, `organizador`, `admin`; `validador` recibe `403`).
   - Antes de crear, ejecuta barrido rápido de expiración de órdenes vencidas de la misma zona para liberar cupos caducos inmediatamente.
   - Consulta `GET /api/events/internal/zones/{zone_id}` en `events-service` para validar existencia del evento y la zona (`event_id` debe coincidir con `zone.event_id`), estado `publicado` y `1 <= quantity <= max_per_order`.
   - Si el payload incluye `coupon_code`, consulta `POST /api/payments/internal/coupons/preview` en `payments-analytics-service` para validar vigencia/límite y calcular `discount_amount` (sin consumir el cupón hasta que el pago se confirme).
   - Invoca `POST /api/events/internal/zones/{zone_id}/reserve` (`{quantity}`) en `events-service`. Si `events-service` retorna `409 Conflict` (sin cupos), propaga **`409 Conflict`** al cliente sin crear la orden.
   - Si la reserva en `events-service` es exitosa, inserta la orden en `tickets_db.orders` con:
     - `order_code`: código único legible `ORD-YYYYMMDD-XXXXXX`.
     - `status = 'pendiente_pago'`.
     - `expires_at = now + timedelta(minutes=RESERVATION_TTL_MINUTES)` (default `15`).
     - **Snapshots inmutables (`RF-12`):** `event_title`, `event_start_at`, `venue`, `city`, `organizer_id`, `zone_name`, `unit_price`, `subtotal_amount`, `coupon_code`, `discount_amount`, `total_amount`.
     - Si por cualquier fallo local la inserción falla después de reservar, ejecuta compensación inmediata llamando `/release`.
2. **Expiración y Cancelación con Liberación de Aforo (`RF-17`):**
   - **Barrido automático y bajo demanda:**
     - `POST /api/tickets/orders/expire-stale` (y llamada interna automática al consultar `/orders/my`, `/orders/{id}`, `/internal/orders/{id}` o crear nuevas órdenes) busca todas las órdenes con `status == 'pendiente_pago'` y `expires_at <= now`.
     - Para cada orden vencida, ejecuta transición atómica `UPDATE orders SET status='expirada' WHERE id=:id AND status='pendiente_pago'`. Si `rowcount == 1`, llama a `POST /api/events/internal/zones/{zone_id}/release` con `source='reservation_expired'`.
   - **Cancelación manual (`POST /api/tickets/orders/{order_id}/cancel`):**
     - Permitida al `comprador` propietario o a `admin` únicamente cuando `status == 'pendiente_pago'`.
     - Cambia a `cancelada` atómicamente y llama a `POST /api/events/internal/zones/{zone_id}/release` con `source='reservation_cancelled'`.
3. **Emisión Automática de Tickets Únicos y QR (`RF-18`, `RF-19`, `RF-20`):**
   - `POST /api/tickets/internal/orders/{order_id}/confirm-payment` (`X-Internal-Token`, llamado por `payments-analytics-service`):
     - Verifica que la orden exista y esté en `pendiente_pago`. Si ya expiró (`expires_at <= now`), la marca `expirada`, libera cupos y retorna `409 Conflict` (`"La reserva expiró"`).
     - Si `coupon_code` y `discount_amount` finales fueron ajustados durante el checkout en `payments-analytics-service`, actualiza el monto final antes de cerrar la orden (nunca después de pagada).
     - Actualiza `order.status = 'pagada'`, `order.payment_id = payment_id`, `order.paid_at = now`.
     - Llama a `POST /api/events/internal/zones/{zone_id}/confirm-sale` en `events-service`.
     - Genera `quantity` filas individuales en `tickets_db.tickets`, cada una con:
       - `ticket_code`: código alfanumérico único verificable `TW-<8 hex uppercase>-<4 hex uppercase>` (ej. `TW-A1B2C3D4-E5F6`).
       - `qr_payload`: igual a `ticket_code` (compacto, escaneable y escribible manualmente en puerta).
       - `status = 'emitido'`.
     - Registra auditoría `TICKETS_ISSUED` en `auth-service`.
   - **Portal "Mis Entradas" (`RF-20`):**
     - `GET /api/tickets/orders/my`: devuelve las órdenes del usuario autenticado (primero expira vencidas), incluyendo `tickets` asociados.
     - `GET /api/tickets/my`: devuelve todos los tickets individuales del usuario autenticado.
     - Aislamiento estricto: un `comprador` que consulte `GET /api/tickets/orders/{id}`, `GET /api/tickets/{id}`, `/pdf` o `/qr` de otro comprador recibe **`403 Forbidden`**.
   - **Descarga PDF y QR (`RF-19`):**
     - `GET /api/tickets/{ticket_id}/qr`: devuelve imagen `image/png` del código QR generado con `qrcode` + `Pillow`.
     - `GET /api/tickets/{ticket_id}/pdf`: consulta `GET /api/payments/internal/settings` (con fallback seguro si falla) para nombre comercial/RUC/dirección/teléfono y genera un PDF limpio (`reportlab`) con los datos del evento, fecha `dd/mm/yyyy HH:MM` (`America/Lima`), recinto, zona, nombre/DNI del asistente, código único `ticket_code`, estado y **imagen QR escaneable**.
4. **Validación / Check-In en Puerta (`RF-21`) — Reglas de Negocio 2 y 3:**
   - `POST /api/tickets/checkin` (roles permitidos: **`validador` y `admin` únicamente**; `organizador` y `comprador` reciben `403`).
   - Payload: `{ "qr_code": "TW-...", "event_id": int | null }`.
   - Evaluación estricta y respuesta inmediata:
     1. Si `qr_code` (normalizado `strip().upper()`) no existe → registra `checkin_logs` con `result='RECHAZADO'`, `reason_code='INVALIDO'` y retorna **`404 Not Found`** con `{valid: false, decision: "RECHAZADO", reason_code: "INVALIDO", message: "RECHAZADO — Código QR inválido o inexistente"}`.
     2. Si se envió `event_id` y `ticket.event_id != event_id` → registra `checkin_logs` y retorna **`409 Conflict`** con `{valid: false, decision: "RECHAZADO", reason_code: "OTRO_EVENTO", message: "RECHAZADO — Este ticket pertenece a otro evento"}`.
     3. Si `ticket.status == 'reembolsado'` → registra `checkin_logs` y retorna **`409 Conflict`** con `{valid: false, decision: "RECHAZADO", reason_code: "REEMBOLSADO", message: "RECHAZADO — Ticket reembolsado"}`.
     4. Si `ticket.status == 'cancelado'` → registra `checkin_logs` y retorna **`409 Conflict`** con `{valid: false, decision: "RECHAZADO", reason_code: "CANCELADO", message: "RECHAZADO — Ticket cancelado"}`.
     5. Si `ticket.status == 'usado'` → registra `checkin_logs` y retorna **`409 Conflict`** con `{valid: false, decision: "RECHAZADO", reason_code: "YA_USADO", message: "RECHAZADO — Ticket ya usado el <dd/mm/yyyy HH:MM:SS>", first_checked_in_at: "<dd/mm/yyyy HH:MM:SS>", checked_in_by_name: "..."}`.
     6. Si `ticket.status == 'emitido'` → ejecuta actualización atómica anti-carrera:
        ```sql
        UPDATE tickets
        SET status = 'usado', checked_in_at = :now, checked_in_by_user_id = :uid, checked_in_by_name = :uname
        WHERE id = :tid AND status = 'emitido'
        ```
        - Si `rowcount == 1`: inserta `checkin_logs (result='VALIDO', reason_code='INGRESO_REGISTRADO')`, envía auditoría `TICKET_CHECKIN` a `auth-service` y retorna **`200 OK`** con `{valid: true, decision: "VALIDO", reason_code: "INGRESO_REGISTRADO", message: "VÁLIDO — Ingreso registrado", ticket: ...}`.
        - Si `rowcount == 0` (concurrencia simultánea en puerta): re-consulta el ticket y retorna `409 Conflict` (`YA_USADO`).
5. **Panel de Asistencia en Vivo (`RF-22`):**
   - `GET /api/tickets/events/{event_id}/attendance` (roles: `validador`, `admin`, `organizador` propietario del evento).
   - Cuenta únicamente tickets activos para asistencia (`status IN ('emitido', 'usado')`, excluyendo `reembolsado` y `cancelado`):
     - `sold_tickets`, `checked_in_tickets`, `pending_checkin_tickets`, `attendance_pct`.
     - Desglose por zona (`by_zone`: `zone_id`, `zone_name`, `sold`, `checked_in`, `occupancy_pct`).
     - Últimos check-ins (`recent_checkins`: `ticket_code`, `attendee_name`, `zone_name`, `checked_in_at` en `dd/mm/yyyy HH:MM:SS`, `validator_name`).
6. **Reembolso Interno (`RF-26` — llamado por `payments-analytics-service`):**
   - `POST /api/tickets/internal/orders/{order_id}/refund` (`X-Internal-Token`):
     - Cambia `order.status = 'reembolsada'`.
     - Actualiza todos los tickets de la orden a `status = 'reembolsado'` (incluyendo los que estaban `emitido`, invalidando su QR de inmediato).
     - Llama a `POST /api/events/internal/zones/{zone_id}/release` con `{quantity: order.quantity, order_id: order.id, source: "refund"}` para devolver cupos si el evento aún no está `finalizado`.
     - Devuelve `{order_id, status: "reembolsada", invalidated_tickets_count, capacity_released}`.

---

## 2. Llamadas Salientes

- `auth-service`: `/api/auth/internal/sessions/validate`, `/api/auth/internal/audit-logs`.
- `events-service`: `/api/events/internal/zones/{zone_id}`, `/reserve`, `/confirm-sale`, `/release`.
- `payments-analytics-service`: `/api/payments/internal/coupons/preview`, `/api/payments/internal/settings`.
