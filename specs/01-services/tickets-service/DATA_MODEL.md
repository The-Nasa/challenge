# Modelo de Datos — `tickets-service` (`tickets_db`)

**Base de Datos Exclusiva:** `tickets_db` (PostgreSQL 16 en Docker/EKS, SQLite `:memory:` en pruebas unitarias).  
**Propiedad:** Ningún otro microservicio puede conectarse ni consultar estas tablas.

---

## 1. Tabla `orders`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador único de la orden |
| `order_code` | `VARCHAR(32)` | `NOT NULL, UNIQUE` | Código legible `ORD-YYYYMMDD-XXXXXX` |
| `buyer_user_id` | `INTEGER` | `NOT NULL` | Referencia lógica al comprador en `auth-service` |
| `buyer_name` | `VARCHAR(150)` | `NOT NULL` | Snapshot nombre del comprador |
| `buyer_email` | `VARCHAR(180)` | `NOT NULL` | Snapshot correo del comprador |
| `attendee_name` | `VARCHAR(150)` | `NOT NULL` | Nombre del asistente principal (impreso en ticket) |
| `attendee_dni` | `VARCHAR(8)` | `NULL` | DNI opcional del asistente |
| `event_id` | `INTEGER` | `NOT NULL` | Referencia lógica al evento en `events-service` |
| `organizer_id` | `INTEGER` | `NOT NULL` | Snapshot del organizador del evento (para control RBAC) |
| `event_title` | `VARCHAR(180)` | `NOT NULL` | Snapshot inmutable del título del evento |
| `event_start_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Snapshot inmutable de fecha/hora inicio |
| `venue` | `VARCHAR(160)` | `NOT NULL` | Snapshot inmutable del recinto |
| `city` | `VARCHAR(100)` | `NOT NULL` | Snapshot inmutable de la ciudad |
| `zone_id` | `INTEGER` | `NOT NULL` | Referencia lógica a la zona en `events-service` |
| `zone_name` | `VARCHAR(80)` | `NOT NULL` | Snapshot inmutable del nombre de la zona |
| `quantity` | `INTEGER` | `NOT NULL, CHECK (quantity >= 1)` | Cantidad de entradas |
| `unit_price` | `NUMERIC(10, 2)` | `NOT NULL` | Snapshot inmutable del precio unitario en `S/` (`RF-12`) |
| `subtotal_amount` | `NUMERIC(10, 2)` | `NOT NULL` | `unit_price * quantity` |
| `coupon_code` | `VARCHAR(40)` | `NULL` | Código promocional aplicado (si aplica) |
| `discount_amount` | `NUMERIC(10, 2)` | `NOT NULL, DEFAULT 0.00` | Descuento aplicado en `S/` |
| `total_amount` | `NUMERIC(10, 2)` | `NOT NULL` | Monto final a pagar (`subtotal_amount - discount_amount`) |
| `status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'pendiente_pago'` | Enum: `pendiente_pago`, `pagada`, `expirada`, `cancelada`, `reembolsada` |
| `payment_id` | `INTEGER` | `NULL` | Referencia lógica al pago confirmado en `payments-analytics-service` |
| `expires_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Límite de reserva (`created_at + 15 min`, `RF-16`) |
| `paid_at` | `TIMESTAMP WITH TIME ZONE` | `NULL` | Fecha/hora de confirmación de pago |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de creación |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de última modificación |

**Índices:** `ix_orders_buyer_user_id`, `ix_orders_event_id`, `ix_orders_status_expires (status, expires_at)`, `ix_orders_order_code` (unique).

---

## 2. Tabla `tickets`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador único del ticket |
| `order_id` | `INTEGER` | `NOT NULL, FOREIGN KEY (orders.id) ON DELETE CASCADE` | Orden padre |
| `buyer_user_id` | `INTEGER` | `NOT NULL` | Propietario del ticket |
| `event_id` | `INTEGER` | `NOT NULL` | Evento asociado |
| `organizer_id` | `INTEGER` | `NOT NULL` | Organizador del evento |
| `event_title` | `VARCHAR(180)` | `NOT NULL` | Snapshot del evento |
| `event_start_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Snapshot de inicio |
| `venue` | `VARCHAR(160)` | `NOT NULL` | Snapshot de recinto |
| `zone_id` | `INTEGER` | `NOT NULL` | Zona asociada |
| `zone_name` | `VARCHAR(80)` | `NOT NULL` | Snapshot de zona |
| `attendee_name` | `VARCHAR(150)` | `NOT NULL` | Nombre del asistente |
| `attendee_dni` | `VARCHAR(8)` | `NULL` | DNI del asistente |
| `unit_price` | `NUMERIC(10, 2)` | `NOT NULL` | Snapshot inmutable de precio unitario (`RF-12`) |
| `ticket_code` | `VARCHAR(32)` | `NOT NULL, UNIQUE` | Código alfanumérico único (`TW-XXXXXXXX-XXXX`) |
| `qr_payload` | `VARCHAR(128)` | `NOT NULL, UNIQUE` | Contenido codificado en el QR (igual a `ticket_code`) |
| `status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'emitido'` | Enum: `emitido`, `usado`, `reembolsado`, `cancelado` |
| `checked_in_at` | `TIMESTAMP WITH TIME ZONE` | `NULL` | Fecha/hora exacta del primer ingreso (`RF-21`, `RF-22`) |
| `checked_in_by_user_id` | `INTEGER` | `NULL` | ID del validador/admin que registró el check-in |
| `checked_in_by_name` | `VARCHAR(150)` | `NULL` | Nombre snapshot del validador |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de emisión |

**Índices:** `ix_tickets_qr_payload` (unique, clave para validación < 2s), `ix_tickets_ticket_code` (unique), `ix_tickets_order_id`, `ix_tickets_buyer_user_id`, `ix_tickets_event_status (event_id, status)`.

---

## 3. Tabla `checkin_logs`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador del intento de check-in |
| `ticket_id` | `INTEGER` | `NULL, FOREIGN KEY (tickets.id) ON DELETE SET NULL` | Ticket involucrado (null si el código no existía) |
| `event_id` | `INTEGER` | `NULL` | Evento validado |
| `qr_code` | `VARCHAR(128)` | `NOT NULL` | Código escaneado/ingresado |
| `validator_user_id` | `INTEGER` | `NOT NULL` | Usuario validador/admin |
| `validator_name` | `VARCHAR(150)` | `NOT NULL` | Nombre del validador |
| `decision` | `VARCHAR(20)` | `NOT NULL` | `VALIDO` o `RECHAZADO` |
| `reason_code` | `VARCHAR(30)` | `NOT NULL` | `INGRESO_REGISTRADO`, `YA_USADO`, `REEMBOLSADO`, `CANCELADO`, `INVALIDO`, `OTRO_EVENTO` |
| `scanned_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Marca temporal exacta del escaneo |

**Índices:** `ix_checkin_logs_event_scanned (event_id, scanned_at)`, `ix_checkin_logs_ticket_id`.
