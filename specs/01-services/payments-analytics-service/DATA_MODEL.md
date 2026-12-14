# Modelo de Datos — `payments-analytics-service` (`payments_db`)

**Base de Datos Exclusiva:** `payments_db` (PostgreSQL 16 en Docker/EKS, SQLite `:memory:` en pruebas unitarias).  
**Propiedad:** Ningún otro microservicio puede conectarse ni consultar estas tablas.

---

## 1. Tabla `payments`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador único del pago |
| `receipt_number` | `VARCHAR(32)` | `NOT NULL, UNIQUE` | Número correlativo de boleta (ej. `B001-000001`) |
| `order_id` | `INTEGER` | `NOT NULL, UNIQUE` | Referencia lógica a `orders.id` en `tickets-service` |
| `order_code` | `VARCHAR(32)` | `NOT NULL` | Snapshot del código de orden |
| `buyer_user_id` | `INTEGER` | `NOT NULL` | Comprador |
| `buyer_name` | `VARCHAR(150)` | `NOT NULL` | Snapshot nombre comprador |
| `buyer_email` | `VARCHAR(180)` | `NOT NULL` | Snapshot correo comprador |
| `event_id` | `INTEGER` | `NOT NULL` | Evento asociado |
| `organizer_id` | `INTEGER` | `NOT NULL` | Organizador dueño del evento (para filtros RBAC de dashboard/reportes) |
| `event_title` | `VARCHAR(180)` | `NOT NULL` | Snapshot del título del evento |
| `zone_name` | `VARCHAR(80)` | `NOT NULL` | Snapshot de la zona |
| `quantity` | `INTEGER` | `NOT NULL` | Cantidad de entradas pagadas |
| `subtotal_amount` | `NUMERIC(10, 2)` | `NOT NULL` | Subtotal antes de descuento (`S/`) |
| `coupon_code` | `VARCHAR(40)` | `NULL` | Cupón aplicado |
| `discount_amount` | `NUMERIC(10, 2)` | `NOT NULL, DEFAULT 0.00` | Monto descontado (`S/`) |
| `amount` | `NUMERIC(10, 2)` | `NOT NULL` | Monto neto pagado (`S/`) |
| `payment_method` | `VARCHAR(20)` | `NOT NULL` | Enum: `yape`, `plin`, `tarjeta`, `transferencia` |
| `operation_number` | `VARCHAR(80)` | `NOT NULL` | Número de operación / transacción |
| `voucher_url` | `VARCHAR(300)` | `NULL` | Ruta relativa `/api/payments/media/<uuid>.<ext>` (RF-24) |
| `status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'confirmado'` | Enum: `confirmado`, `reembolsado` |
| `paid_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha y hora de confirmación |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de registro |

**Índices:** `ix_payments_order_id` (unique), `ix_payments_event_id`, `ix_payments_status_paid_at (status, paid_at)`, `ix_payments_organizer_id`, `ix_payments_buyer_user_id`.

---

## 2. Tabla `refunds`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador del reembolso |
| `payment_id` | `INTEGER` | `NOT NULL, UNIQUE, FOREIGN KEY (payments.id) ON DELETE CASCADE` | Pago reembolsado |
| `order_id` | `INTEGER` | `NOT NULL` | Orden asociada |
| `amount` | `NUMERIC(10, 2)` | `NOT NULL` | Monto reembolsado (`S/`) |
| `reason` | `TEXT` | `NOT NULL` | Motivo obligatorio del reembolso (RF-26) |
| `refunded_by_user_id` | `INTEGER` | `NOT NULL` | Admin que ejecutó el reembolso |
| `refunded_by_name` | `VARCHAR(150)` | `NOT NULL` | Nombre snapshot del admin |
| `capacity_released` | `BOOLEAN` | `NOT NULL, DEFAULT TRUE` | Indica si se devolvieron cupos (false si evento ya finalizado) |
| `refunded_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha/hora exacta del reembolso |

**Índices:** `ix_refunds_payment_id` (unique), `ix_refunds_refunded_at`.

---

## 3. Tabla `coupons`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador del cupón |
| `code` | `VARCHAR(40)` | `NOT NULL, UNIQUE` | Código promocional en mayúsculas (ej. `BIENVENIDO10`) |
| `discount_type` | `VARCHAR(20)` | `NOT NULL` | Enum: `percentage`, `fixed` |
| `discount_value` | `NUMERIC(10, 2)` | `NOT NULL, CHECK (discount_value > 0)` | Porcentaje (`1..100`) o monto fijo en `S/` |
| `valid_from` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Inicio de vigencia |
| `valid_until` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fin de vigencia |
| `max_uses` | `INTEGER` | `NOT NULL, CHECK (max_uses >= 1)` | Límite máximo de usos |
| `current_uses` | `INTEGER` | `NOT NULL, DEFAULT 0, CHECK (current_uses >= 0)` | Usos acumulados |
| `event_id` | `INTEGER` | `NULL` | Opcional: restringe el cupón a un evento específico |
| `is_active` | `BOOLEAN` | `NOT NULL, DEFAULT TRUE` | Estado habilitado/deshabilitado |
| `created_by_user_id` | `INTEGER` | `NOT NULL` | Usuario creador |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de creación |

**Índices:** `ix_coupons_code` (unique), `ix_coupons_event_id`.

---

## 4. Tabla `platform_settings`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY` | Singleton (`id = 1`) |
| `business_name` | `VARCHAR(160)` | `NOT NULL` | Nombre comercial de la plataforma/productora |
| `ruc` | `VARCHAR(11)` | `NULL` | RUC opcional (11 dígitos) |
| `logo_url` | `VARCHAR(300)` | `NULL` | Ruta relativa `/api/payments/media/<uuid>.<ext>` |
| `phone` | `VARCHAR(30)` | `NULL` | Teléfono de contacto |
| `address` | `VARCHAR(250)` | `NULL` | Dirección comercial usada en PDFs |
| `support_email` | `VARCHAR(180)` | `NULL` | Correo de soporte |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Última actualización |
