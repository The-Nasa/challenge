# Contrato de API REST — Sistema de Gestión de Pensión de Comidas

## 1. Convenciones Globales

- **Prefijo de API:** `/api/v1` (excepto `/health` en la raíz).
- **Autenticación:** Header `Authorization: Bearer <access_token>` (JWT HS256 validado contra `user_sessions`).
- **Formato de fechas en JSON:** ISO `YYYY-MM-DD` para fechas puras (`start_date`, `end_date`, `payment_date`, `menu_date`, `delivery_date`) y además campos formateados o formato `dd/mm/yyyy` en vistas/PDF/Excel; ISO-8601 con zona horaria para timestamps.
- **Formato de montos en JSON:** `Decimal` serializado con 2 decimales (ej. `150.00` o `"150.00"` — aceptar número o string decimal en requests, retornar `float`/número redondeado a 2 decimales o string consistente; **estándar elegido:** número con 2 decimales en JSON como `150.00`, internamente `Decimal(10, 2)` en Python/SQLAlchemy).
- **Formato estándar de errores:**
  ```json
  {
    "detail": "Mensaje descriptivo en español",
    "code": "ERROR_CODE_OPCIONAL"
  }
  ```
- **Códigos HTTP estándar:**
  - `200 OK` / `201 Created`: éxito
  - `400 Bad Request`: regla de negocio incumplida
  - `401 Unauthorized`: sin token, token inválido, sesión revocada o expirada por inactividad (30 min)
  - `403 Forbidden`: rol sin permiso (`operador` intentando ruta de `admin`)
  - `404 Not Found`: recurso inexistente
  - `409 Conflict`: duplicado (DNI, celular, correo, nombre de plan) o conflicto de estado (`RF-21` suscripción activa duplicada, solapamiento de suspensión)
  - `422 Unprocessable Entity`: error de validación Pydantic (DNI != 8 dígitos, celular != 9 dígitos, monto <= 0)
  - `423 Locked`: cuenta bloqueada temporalmente tras 5 intentos fallidos (`RF-06`)

---

## 2. Salud y Endpoints Públicos (Sin Autenticación)

### `GET /health`
- **Roles:** Público
- **Response `200 OK`:**
  ```json
  {
    "status": "ok",
    "database": "connected",
    "timezone": "America/Lima",
    "server_time": "13/12/2026 11:30:00",
    "version": "1.0.0"
  }
  ```
- **Error `503 Service Unavailable`:** si falla `SELECT 1` en SQLite.

### `GET /api/v1/public/menu/today` (`RF-33`)
- **Roles:** Público
- **Query params:** `date` (opcional `YYYY-MM-DD`, defecto hoy `America/Lima`)
- **Response `200 OK`:**
  ```json
  {
    "business_name": "Mi Pensión de Comidas",
    "business_phone": "987654321",
    "logo_url": "/api/v1/business/logo",
    "menu_date": "2026-12-13",
    "menu_date_formatted": "13/12/2026",
    "menu": {
      "entrada": "Causa rellena",
      "plato_fondo": "Lomo saltado",
      "bebida": "Chicha morada",
      "postre": "Mazamorra morada",
      "notes": ""
    },
    "whatsapp_share_url": "https://wa.me/?text=..."
  }
  ```
  *(Si no hay menú registrado para la fecha, `menu` es `null` y `whatsapp_share_url` es `null`.)*

### `GET /api/v1/business/public` (`RF-49`)
- **Roles:** Público
- **Response `200 OK`:** `{ "business_name", "ruc", "phone", "address", "logo_url" }`

### `GET /api/v1/business/logo` (`RF-49`)
- **Roles:** Público
- **Response `200 OK`:** Imagen binaria (`image/png`, `image/jpeg`, `image/webp`) o `404` si no hay logo cargado.

---

## 3. Módulo 1: Autenticación y Usuarios (`RF-01`..`RF-06`)

### `POST /api/v1/auth/login` (`RF-01`, `RF-06`)
- **Roles:** Público
- **Request:** `{ "email": "admin@pension.local", "password": "string" }`
- **Response `200 OK`:**
  ```json
  {
    "access_token": "<jwt>",
    "token_type": "bearer",
    "expires_in_minutes": 30,
    "user": { "id": 1, "full_name": "...", "email": "...", "role": "admin", "is_active": true }
  }
  ```
- **Errores:** `401` credenciales inválidas o usuario desactivado; `423 Locked` (`code: "ACCOUNT_LOCKED"`) tras 5 intentos fallidos (15 min).

### `POST /api/v1/auth/logout` (`RF-02`)
- **Roles:** `admin`, `operador`
- **Response `200 OK`:** `{ "message": "Sesión cerrada correctamente" }` (revoca `user_sessions.revoked_at`).

### `GET /api/v1/auth/me` (`RF-01`, `RF-02`)
- **Roles:** `admin`, `operador`
- **Response `200 OK`:** `{ "id", "full_name", "email", "role", "is_active", "session_expires_at" }`

### `POST /api/v1/auth/forgot-password` (`RF-03`)
- **Roles:** Público
- **Request:** `{ "email": "operador@pension.local" }`
- **Response `200 OK`:**
  ```json
  {
    "message": "Si el correo existe, se enviaron instrucciones para restablecer la contraseña.",
    "demo_reset_token": "<token_solo_cuando_SMTP_HOST_esta_vacio_y_usuario_existe_o_null>"
  }
  ```

### `POST /api/v1/auth/reset-password` (`RF-03`)
- **Roles:** Público
- **Request:** `{ "token": "string", "new_password": "string (min 8 chars)" }`
- **Response `200 OK`:** `{ "message": "Contraseña actualizada correctamente" }`
- **Errores:** `400` token inválido, expirado o ya utilizado.

### `GET /api/v1/users` (`RF-05`)
- **Roles:** `admin`
- **Response `200 OK`:** Lista de usuarios (`id`, `full_name`, `email`, `role`, `is_active`, `locked_until`, `created_at`).

### `POST /api/v1/users` (`RF-04`, `RF-05`)
- **Roles:** `admin`
- **Request:** `{ "full_name": "string", "email": "email", "password": "string (min 8)", "role": "operador|admin" }`
- **Response `201 Created`:** Usuario creado. `409` si correo duplicado.

### `PUT /api/v1/users/{user_id}` (`RF-05`)
- **Roles:** `admin`
- **Request:** `{ "full_name"?, "email"?, "password"?, "role"?, "is_active"?, "unlock"? }`
- **Response `200 OK`:** Usuario actualizado. `400` si intenta desactivarse a sí mismo.

### `PATCH /api/v1/users/{user_id}/status` (`RF-05`)
- **Roles:** `admin`
- **Request:** `{ "is_active": false }`
- **Response `200 OK`:** Usuario actualizado (al desactivar, revoca sesiones activas del usuario).

---

## 4. Módulo 2: Clientes (`RF-07`..`RF-11`)

### `GET /api/v1/clients` (`RF-09`)
- **Roles:** `admin`, `operador`
- **Query params:**
  - `search`: busca por substring insensible a mayúsculas en `full_name`, `dni` o `phone`
  - `status`: `activo | suspendido | moroso | inactivo | todos` (defecto `todos`)
  - `zone`: filtro opcional por zona
- **Response `200 OK`:** Array de clientes enriquecidos con `derived_status` (`activo`, `suspendido`, `moroso`, `sin_plan`, `inactivo`), `current_subscription` (resumen), `pending_debt` (`Decimal`), `credit_balance` (`Decimal`).

### `POST /api/v1/clients` (`RF-07`, `RF-11`)
- **Roles:** `admin`
- **Request:**
  ```json
  {
    "full_name": "Juan Pérez",
    "dni": "12345678",
    "phone": "987654321",
    "address": "Av. Arequipa 1234",
    "reference": "Frente al parque",
    "zone": "Miraflores",
    "route_order": 1,
    "email": "juan@ejemplo.com",
    "notes": "Sin ají, alérgico al maní"
  }
  ```
- **Validaciones:** `dni` regex `^\d{8}$` (único), `phone` regex `^\d{9}$` (único), `email` opcional válido.
- **Response `201 Created`:** Cliente creado. `409` si DNI o celular ya existen; `422` si formato inválido.

### `GET /api/v1/clients/{client_id}` (`RF-10`)
- **Roles:** `admin`, `operador`
- **Response `200 OK`:** Ficha completa del cliente:
  - Datos personales + `credit_balance` + `derived_status` + `is_moroso` + `total_pending_debt`
  - `current_subscription`: suscripción vigente/más reciente con `pending_balance`, `days_remaining`, `suspensions`
  - `subscriptions`: historial de suscripciones
  - `payments`: historial de pagos (con `is_voided`, `receipt_number`, `voucher_url`)
  - `deliveries`: historial reciente de entregas
  - `whatsapp_collection_url` (`RF-41`, si tiene deuda o vencida) y `whatsapp_renewal_url` (`RF-42`, si tiene suscripción `por_vencer` o `vencida`)

### `PUT /api/v1/clients/{client_id}` (`RF-08`, `RF-11`)
- **Roles:** `admin`
- **Request:** Campos editables del cliente (`full_name`, `dni`, `phone`, `address`, `reference`, `zone`, `route_order`, `email`, `notes`).
- **Response `200 OK`:** Cliente actualizado. `409` si nuevo DNI/celular pertenece a otro cliente.

### `PATCH /api/v1/clients/{client_id}/status` (`RF-08`)
- **Roles:** `admin`
- **Request:** `{ "is_active": false }`
- **Response `200 OK`:** Cliente activado/desactivado (nunca eliminado físicamente).

---

## 5. Módulo 3: Planes de Pensión (`RF-12`..`RF-15`)

### `GET /api/v1/plans` (`RF-12`..`RF-15`)
- **Roles:** `admin`, `operador`
- **Query params:** `active_only` (`true|false`, defecto `false`)
- **Response `200 OK`:** Lista de planes con `total_service_days` calculado (`5/6`, `10/12`, `20/24`).

### `POST /api/v1/plans` (`RF-12`, `RF-13`)
- **Roles:** `admin`
- **Request:**
  ```json
  {
    "name": "Almuerzo Mensual L-V",
    "description": "Almuerzo casero completo",
    "price": 240.00,
    "duration_type": "mensual",
    "service_days": "lunes_a_viernes",
    "included_meals": "Solo almuerzo"
  }
  ```
- **Response `201 Created`:** Plan creado. `409` si `name` duplicado; `422` si `price <= 0` o enum inválido.

### `PUT /api/v1/plans/{plan_id}` (`RF-14`)
- **Roles:** `admin`
- **Request:** `{ "name"?, "description"?, "price"?, "duration_type"?, "service_days"?, "included_meals"? }`
- **Regla `RF-14`:** Modifica únicamente el registro en `plans`; **NO modifica** `agreed_price` ni snapshots de ninguna suscripción ya creada.
- **Response `200 OK`:** Plan actualizado.

### `PATCH /api/v1/plans/{plan_id}/status` (`RF-15`)
- **Roles:** `admin`
- **Request:** `{ "is_active": false }`
- **Response `200 OK`:** Plan activado o desactivado.

---

## 6. Módulo 4: Suscripciones (`RF-16`..`RF-21`)

### `GET /api/v1/subscriptions` (`RF-17`)
- **Roles:** `admin`
- **Query params:** `status` (`pendiente_pago|activa|por_vencer|vencida|suspendida|cancelada`), `client_id`
- **Comportamiento:** Ejecuta `sync_subscription_statuses` antes de responder.
- **Response `200 OK`:** Lista de suscripciones con `client_name`, `client_dni`, `pending_balance`, `total_paid`, `days_remaining`, `suspensions`.

### `POST /api/v1/subscriptions` (`RF-16`, `RF-21`, `RF-29`)
- **Roles:** `admin`
- **Request:**
  ```json
  {
    "client_id": 1,
    "plan_id": 2,
    "start_date": "2026-12-14",
    "apply_credit": true,
    "notes": ""
  }
  ```
- **Reglas:**
  - Cliente debe estar `is_active = True`; plan debe estar `is_active = True`.
  - Rechaza con **`409 Conflict`** (`code: "ACTIVE_SUBSCRIPTION_EXISTS"`) si el cliente ya tiene una suscripción en `pendiente_pago`, `activa`, `por_vencer` o `suspendida` (`RF-21`).
  - Calcula `end_date` automáticamente (`RF-16`).
  - Si `apply_credit=true` y `client.credit_balance > 0`, aplica saldo a favor automáticamente (`RF-29`).
  - Registra entrada en `audit_logs` (`RF-50`).
- **Response `201 Created`:** Suscripción creada con `pending_balance`, `credit_applied`, `status`.

### `GET /api/v1/subscriptions/{subscription_id}` (`RF-17`)
- **Roles:** `admin`
- **Response `200 OK`:** Detalle completo de suscripción con `pending_balance`, pagos asociados y suspensiones.

### `POST /api/v1/subscriptions/{subscription_id}/suspend` (`RF-18`, Regla 6)
- **Roles:** `admin`
- **Request:**
  ```json
  {
    "start_date": "2026-12-16",
    "end_date": "2026-12-18",
    "reason": "Viaje familiar"
  }
  ```
- **Response `200 OK`:**
  ```json
  {
    "subscription": { "...": "..." },
    "suspension": {
      "id": 1,
      "start_date": "2026-12-16",
      "end_date": "2026-12-18",
      "reason": "Viaje familiar",
      "suspended_service_days": 3,
      "previous_end_date": "2026-12-25",
      "new_end_date": "2026-12-30"
    }
  }
  ```
- **Errores:** `400` estado no suspendible o rango sin días de servicio; `409` solapamiento con otra suspensión.

### `POST /api/v1/subscriptions/{subscription_id}/renew` (`RF-19`, `RF-29`)
- **Roles:** `admin`
- **Request (opcional / cuerpo vacío `{}` permitido para 1 clic):** `{ "start_date"?: "YYYY-MM-DD", "apply_credit": true }`
- **Response `201 Created`:** `{ "previous_subscription_id", "subscription", "credit_applied", "pending_balance" }`.

### `POST /api/v1/subscriptions/{subscription_id}/change-plan` (`RF-20`)
- **Roles:** `admin`
- **Request:** `{ "new_plan_id": 3 }`
- **Response `200 OK`:**
  ```json
  {
    "old_subscription_id": 10,
    "new_subscription": { "...": "..." },
    "remaining_days": 10,
    "unused_value": 120.00,
    "new_prorated_cost": 150.00,
    "difference": 30.00,
    "credit_used": 0.00,
    "credit_generated": 0.00,
    "amount_to_pay": 30.00
  }
  ```
- **Errores:** `400` si la suscripción no está `activa`/`por_vencer`, si `new_plan_id` es el mismo plan o está inactivo, o si `remaining_days == 0`.

### `POST /api/v1/subscriptions/{subscription_id}/cancel` (`RF-17`)
- **Roles:** `admin`
- **Request:** `{ "reason": "Cancelación solicitada por el cliente" }`
- **Response `200 OK`:** Suscripción en estado `cancelada` + registro en `audit_logs`.

---

## 7. Módulo 5: Pagos (`RF-22`..`RF-29`)

### `GET /api/v1/payments` (`RF-22`..`RF-26`)
- **Roles:** `admin`
- **Query params:** `client_id`, `subscription_id`, `date_from`, `date_to`, `method`, `include_voided` (defecto `true`), `include_internal` (defecto `false`)
- **Response `200 OK`:** Lista de pagos con `client_name`, `client_dni`, `plan_name`, `receipt_number`, `has_voucher`, `is_voided`, `void_reason`, `voided_by_email`.

### `POST /api/v1/payments` (`RF-22`, `RF-23`, `RF-25`, `RF-29`, Reglas 3 y 5)
- **Roles:** `admin`
- **Request:**
  ```json
  {
    "client_id": 1,
    "subscription_id": 5,
    "amount": 150.00,
    "payment_date": "2026-12-13",
    "method": "yape",
    "operation_number": "YAPE-998877",
    "notes": "Pago completo"
  }
  ```
  - `method` permitido: `efectivo | yape | plin | transferencia`.
  - `subscription_id`: opcional (si se omite y el cliente tiene suscripción viva con deuda, se imputa automáticamente; si no tiene deuda, se registra como pago adelantado a `credit_balance` `RF-29`).
- **Response `201 Created`:**
  ```json
  {
    "payment": {
      "id": 12,
      "receipt_number": "REC-000012",
      "amount": 150.00,
      "applied_amount": 120.00,
      "credit_generated": 30.00,
      "method": "yape",
      "is_voided": false
    },
    "subscription_status": "activa",
    "subscription_pending_balance": 0.00,
    "client_credit_balance": 30.00
  }
  ```

### `POST /api/v1/payments/{payment_id}/voucher` (`RF-24`)
- **Roles:** `admin`
- **Content-Type:** `multipart/form-data` (campo `file`: JPG/PNG/WEBP, máx. 5 MB)
- **Response `200 OK`:** `{ "payment_id": 12, "voucher_url": "/api/v1/payments/12/voucher" }`
- **Errores:** `400` tipo de archivo inválido o > 5 MB.

### `GET /api/v1/payments/{payment_id}/voucher` (`RF-24`)
- **Roles:** `admin`
- **Response `200 OK`:** Imagen binaria del comprobante. `404` si no existe.

### `POST /api/v1/payments/{payment_id}/void` (`RF-26`, Regla 4)
- **Roles:** `admin`
- **Request:** `{ "void_reason": "Error en monto digitado" }` (obligatorio, mín. 3 caracteres)
- **Comportamiento:** Marca `is_voided = True`, guarda `void_reason`, `voided_by`, `voided_at`, revierte `credit_generated`, recalcula `pending_balance` y estado de la suscripción, y registra en `audit_logs`.
- **Response `200 OK`:** `{ "payment", "subscription_status", "subscription_pending_balance", "client_credit_balance" }`.
- **Errores:** `400` si ya estaba anulado o es interno no anulable; `409` si el saldo a favor generado ya fue consumido.

### `GET /api/v1/payments/{payment_id}/receipt` (`RF-27`, `RF-49`)
- **Roles:** `admin`
- **Response `200 OK`:** `application/pdf` (`Content-Disposition: inline; filename="recibo-REC-000012.pdf"`), generado con ReportLab incluyendo datos del negocio (`RF-49`), cliente, plan, monto, saldo pendiente y sello `"ANULADO"` si corresponde.

### `GET /api/v1/payments/morosos` (`RF-28`, `RF-41`)
- **Roles:** `admin`
- **Response `200 OK`:** Lista ordenada descendentemente por `days_overdue`:
  ```json
  [
    {
      "client_id": 3,
      "full_name": "María López",
      "dni": "87654321",
      "phone": "912345678",
      "subscription_id": 7,
      "plan_name": "Almuerzo Mensual L-V",
      "subscription_status": "vencida",
      "end_date": "2026-12-08",
      "pending_balance": 120.00,
      "days_overdue": 5,
      "whatsapp_collection_url": "https://wa.me/51912345678?text=..."
    }
  ]
  ```

---

## 8. Módulo 6: Menú del Día (`RF-30`..`RF-33`)

### `GET /api/v1/menus/today` (`RF-30`)
- **Roles:** `admin`, `operador`
- **Response `200 OK`:** Menú de la fecha actual `America/Lima` (o `null`) + `whatsapp_share_url`.

### `GET /api/v1/menus/week` (`RF-31`)
- **Roles:** `admin`, `operador`
- **Query params:** `week_start` (opcional `YYYY-MM-DD`, defecto lunes de la semana actual en `America/Lima`)
- **Response `200 OK`:** `{ "week_start": "YYYY-MM-DD", "week_end": "YYYY-MM-DD", "days": [ { "menu_date", "day_name_es", "menu": {...}|null } ] }` (7 días Lun–Dom).

### `PUT /api/v1/menus/{menu_date}` (`RF-30`, `RF-31`)
- **Roles:** `admin`
- **Request:** `{ "entrada": "string", "plato_fondo": "string", "bebida": "string", "postre": "string", "notes": "" }`
- **Response `200 OK`:** Menú creado o actualizado (upsert por `menu_date`).

### `POST /api/v1/menus/copy-week` (`RF-32`)
- **Roles:** `admin`
- **Request:** `{ "source_week_start": "2026-12-07", "target_week_start": "2026-12-14", "overwrite": true }`
- **Response `200 OK`:** `{ "copied_count": 6, "days": [...] }`

---

## 9. Módulo 7: Entregas (`RF-34`..`RF-39`, Regla 2)

### `GET /api/v1/deliveries/daily` (`RF-34`, `RF-36`, Regla 2)
- **Roles:** `admin`, `operador`
- **Query params:** `date` (opcional `YYYY-MM-DD`, defecto hoy `America/Lima`), `zone`, `status`
- **Comportamiento:** Sincroniza suscripciones, evalúa elegibilidad (Regla 2), autogenera registros `pendiente` para elegibles, elimina `pendiente` de clientes no elegibles y ordena por `zone_snapshot ASC, route_order_snapshot ASC, client_name ASC`.
- **Response `200 OK`:**
  ```json
  {
    "date": "2026-12-14",
    "date_formatted": "14/12/2026",
    "summary": { "total": 12, "pendiente": 8, "entregada": 3, "no_entregada": 1, "reprogramada": 0 },
    "zones": ["Miraflores", "San Isidro"],
    "items": [
      {
        "id": 45,
        "delivery_date": "2026-12-14",
        "client_id": 1,
        "client_name": "Juan Pérez",
        "client_phone": "987654321",
        "address": "Av. Arequipa 1234",
        "reference": "Frente al parque",
        "notes": "Sin ají",
        "included_meals": "Solo almuerzo",
        "zone": "Miraflores",
        "route_order": 1,
        "subscription_id": 5,
        "status": "pendiente",
        "delivered_at": null,
        "failure_reason": null,
        "non_delivery_policy": null,
        "rescheduled_to_date": null
      }
    ]
  }
  ```

### `PATCH /api/v1/deliveries/{delivery_id}` (`RF-35`, `RF-37`, `RF-38`)
- **Roles:** `admin`, `operador`
- **Request:**
  ```json
  {
    "status": "entregada | no_entregada | reprogramada",
    "delivered_at": "2026-12-14T13:15:00-05:00",
    "failure_reason": "Cliente no se encontraba",
    "non_delivery_policy": "reponer | descontar",
    "rescheduled_to_date": "2026-12-15",
    "notes": ""
  }
  ```
- **Reglas:**
  - `entregada`: establece `delivered_at` (automáticamente `now_lima` si no se envía).
  - `no_entregada`: `failure_reason` obligatorio (`422`/`400` si vacío); aplica política `reponer` (extiende `subscription.end_date` en 1 día de servicio) o `descontar` (acredita tarifa diaria en `client.credit_balance`) una sola vez (`policy_applied=True`).
  - `reprogramada`: guarda `rescheduled_to_date` (defecto siguiente día de servicio).
- **Response `200 OK`:** Entrega actualizada + `policy_effect` descriptivo (`new_end_date` o `credit_added`).

### `PATCH /api/v1/deliveries/reorder` (`RF-36`)
- **Roles:** `admin`, `operador`
- **Request:** `{ "items": [ { "delivery_id": 45, "zone": "Miraflores", "route_order": 1 } ] }`
- **Response `200 OK`:** `{ "updated": 1 }`

### `GET /api/v1/deliveries` (`RF-39`)
- **Roles:** `admin`, `operador`
- **Query params:** `client_id`, `date_from`, `date_to`, `status`, `zone`
- **Response `200 OK`:** Historial de entregas ordenado por `delivery_date DESC, zone_snapshot ASC, route_order_snapshot ASC`.

---

## 10. Módulo 8: Notificaciones y WhatsApp (`RF-40`..`RF-42`)

### `GET /api/v1/notifications` (`RF-40`, `RF-41`, `RF-42`)
- **Roles:** `admin`
- **Response `200 OK`:**
  ```json
  {
    "expiring_count": 2,
    "expired_count": 1,
    "total_alerts": 3,
    "expiring_soon": [
      {
        "subscription_id": 5,
        "client_id": 1,
        "client_name": "Juan Pérez",
        "client_phone": "987654321",
        "plan_name": "Almuerzo Mensual L-V",
        "end_date": "2026-12-15",
        "days_remaining": 2,
        "whatsapp_renewal_url": "https://wa.me/51987654321?text=..."
      }
    ],
    "expired": [
      {
        "subscription_id": 7,
        "client_id": 3,
        "client_name": "María López",
        "client_phone": "912345678",
        "plan_name": "Almuerzo Mensual L-V",
        "end_date": "2026-12-08",
        "days_overdue": 5,
        "pending_balance": 120.00,
        "whatsapp_collection_url": "https://wa.me/51912345678?text=...",
        "whatsapp_renewal_url": "https://wa.me/51912345678?text=..."
      }
    ]
  }
  ```

---

## 11. Módulo 9: Dashboard y Reportes (`RF-43`..`RF-48`)

### `GET /api/v1/dashboard` (`RF-43`, `RF-44`)
- **Roles:** `admin`
- **Response `200 OK`:**
  ```json
  {
    "monthly_income": 3450.00,
    "active_clients_count": 18,
    "expiring_subscriptions_count": 3,
    "morosos_count": 2,
    "today_deliveries": {
      "total": 16,
      "pendiente": 10,
      "entregada": 5,
      "no_entregada": 1,
      "reprogramada": 0
    },
    "income_last_6_months": [
      { "month": "2026-07", "label": "Jul 2026", "total": 2800.00 },
      { "month": "2026-08", "label": "Ago 2026", "total": 3100.00 },
      { "month": "2026-09", "label": "Sep 2026", "total": 2950.00 },
      { "month": "2026-10", "label": "Oct 2026", "total": 3200.00 },
      { "month": "2026-11", "label": "Nov 2026", "total": 3300.00 },
      { "month": "2026-12", "label": "Dic 2026", "total": 3450.00 }
    ]
  }
  ```

### `GET /api/v1/reports/payments` (`RF-45`, `RF-48`)
- **Roles:** `admin`
- **Query params:** `date_from`, `date_to`, `method`, `include_voided` (defecto `false`), `export` (`json|xlsx|pdf`, defecto `json`)
- **Response:** JSON `{ "total_amount", "count", "by_method", "items": [...] }`, o descarga binaria `.xlsx` (`application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`) o `.pdf` (`application/pdf`).

### `GET /api/v1/reports/debts` (`RF-46`, `RF-48`)
- **Roles:** `admin`
- **Query params:** `export` (`json|xlsx|pdf`, defecto `json`)
- **Response:** JSON `{ "total_debt", "count", "items": [...] }` (todos los clientes con deuda pendiente > 0 o suscripción vencida), o archivo `.xlsx`/`.pdf`.

### `GET /api/v1/reports/deliveries` (`RF-47`, `RF-48`)
- **Roles:** `admin`
- **Query params:** `date_from`, `date_to`, `client_id`, `status`, `zone`, `export` (`json|xlsx|pdf`, defecto `json`)
- **Response:** JSON `{ "summary": {...}, "items": [...] }`, o archivo `.xlsx`/`.pdf`.

---

## 12. Módulo 10: Configuración, Auditoría y Backups (`RF-49`..`RF-51`)

### `GET /api/v1/business` (`RF-49`)
- **Roles:** `admin`, `operador`
- **Response `200 OK`:** Datos completos de `business_settings` (`business_name`, `ruc`, `phone`, `address`, `logo_url`, `default_non_delivery_policy`).

### `PUT /api/v1/business` (`RF-49`, `RF-38`)
- **Roles:** `admin`
- **Request:** `{ "business_name", "ruc" (opcional `^\d{11}$`), "phone", "address", "default_non_delivery_policy": "reponer|descontar" }`
- **Response `200 OK`:** Configuración actualizada + entrada en `audit_logs`.

### `POST /api/v1/business/logo` (`RF-49`)
- **Roles:** `admin`
- **Content-Type:** `multipart/form-data` (`file`: JPG/PNG/WEBP, máx. 2 MB)
- **Response `200 OK`:** `{ "logo_url": "/api/v1/business/logo" }`

### `GET /api/v1/audit-logs` (`RF-50`)
- **Roles:** `admin`
- **Query params:** `entity_type`, `entity_id`, `user_id`, `date_from`, `date_to`, `limit` (defecto 100, máx. 500)
- **Response `200 OK`:** Lista de eventos de auditoría ordenados por `created_at DESC`.

### `GET /api/v1/backups` (`RF-51`)
- **Roles:** `admin`
- **Response `200 OK`:** `{ "backup_enabled": true, "retention_days": 14, "backups": [ { "filename", "size_bytes", "created_at" } ] }`

### `POST /api/v1/backups/run` (`RF-51`)
- **Roles:** `admin`
- **Response `201 Created`:** `{ "filename": "pension_backup_20261213_113000.db", "size_bytes": 122880, "created_at": "..." }`

### `GET /api/v1/backups/{filename}/download` (`RF-51`)
- **Roles:** `admin`
- **Validación:** `filename` debe cumplir regex estricto `^pension_backup_\d{8}_\d{6}\.db$` (anti path-traversal).
- **Response `200 OK`:** Archivo binario `application/x-sqlite3`.

---

## 13. Matriz de Trazabilidad Completa (100% Cobertura)

### 13.1 Requerimientos Funcionales (`RF-01` a `RF-51`)

| ID | Requerimiento | Endpoint(s) | Pantalla(s) Frontend |
|---|---|---|---|
| RF-01 | Login con correo y contraseña | `POST /api/v1/auth/login`, `GET /api/v1/auth/me` | `/login` |
| RF-02 | Cierre de sesión y expiración 30 min inactividad | `POST /api/v1/auth/logout`, middleware `user_sessions` | Header / `Layout.jsx` + redirección `/login` |
| RF-03 | Recuperación de contraseña por correo | `POST /api/v1/auth/forgot-password`, `POST /api/v1/auth/reset-password` | `/forgot-password`, `/reset-password` |
| RF-04 | Roles Admin y Operador | RBAC dependencies en todos los routers | Rutas protegidas + menú por rol en `Layout.jsx` |
| RF-05 | Admin crea, edita y desactiva operadores | `GET/POST /api/v1/users`, `PUT /api/v1/users/{id}`, `PATCH /api/v1/users/{id}/status` | `/usuarios` |
| RF-06 | Bloqueo temporal tras 5 intentos fallidos | `POST /api/v1/auth/login` (`423 Locked`) | `/login` |
| RF-07 | Registrar cliente con campos completos | `POST /api/v1/clients` | `/clientes` (modal nuevo) |
| RF-08 | Editar y desactivar cliente (sin borrar) | `PUT /api/v1/clients/{id}`, `PATCH /api/v1/clients/{id}/status` | `/clientes`, `/clientes/:id` |
| RF-09 | Listado con búsqueda nombre/DNI/celular y filtros estado | `GET /api/v1/clients?search=&status=` | `/clientes` |
| RF-10 | Ficha del cliente (plan, pagos, entregas, deuda) | `GET /api/v1/clients/{id}` | `/clientes/:id` |
| RF-11 | Validar DNI (8 dígitos) y celular (9 dígitos) únicos | Validación Pydantic + UNIQUE en `clients` | `/clientes` |
| RF-12 | Crear planes (nombre, precio, duración, comidas) | `POST /api/v1/plans` | `/planes` |
| RF-13 | Definir días de servicio (L-V, L-S) | `POST/PUT /api/v1/plans` (`service_days`) | `/planes` |
| RF-14 | Editar precio sin afectar suscripciones activas | `PUT /api/v1/plans/{id}` + `agreed_price` snapshot | `/planes` |
| RF-15 | Activar o desactivar planes | `PATCH /api/v1/plans/{id}/status` | `/planes` |
| RF-16 | Asignar plan con fecha inicio y vencimiento automático | `POST /api/v1/subscriptions` | `/suscripciones`, `/clientes/:id` |
| RF-17 | 6 estados de suscripción | `GET /api/v1/subscriptions`, `sync_subscription_statuses`, `POST .../cancel` | `/suscripciones`, `/clientes/:id` |
| RF-18 | Suspender temporalmente y reponer días al final | `POST /api/v1/subscriptions/{id}/suspend` | `/suscripciones`, `/clientes/:id` |
| RF-19 | Renovar suscripción con un clic (mismo plan) | `POST /api/v1/subscriptions/{id}/renew` | `/suscripciones`, `/clientes/:id` |
| RF-20 | Cambiar plan a mitad de periodo con prorrateo | `POST /api/v1/subscriptions/{id}/change-plan` | `/suscripciones`, `/clientes/:id` |
| RF-21 | Un cliente no puede tener 2 suscripciones activas | `POST /api/v1/subscriptions` (`409`) + índice único parcial | `/suscripciones`, `/clientes/:id` |
| RF-22 | Registrar pago (cliente, monto, fecha, método, N° op.) | `POST /api/v1/payments` | `/pagos`, `/clientes/:id` |
| RF-23 | Pagos parciales y cálculo de saldo pendiente | `POST /api/v1/payments`, `GET /api/v1/subscriptions/{id}` | `/pagos`, `/clientes/:id` |
| RF-24 | Adjuntar foto del comprobante | `POST/GET /api/v1/payments/{id}/voucher` | `/pagos`, `/clientes/:id` |
| RF-25 | Pago completo activa suscripción automáticamente | `POST /api/v1/payments` -> transición a `activa`/`por_vencer` | `/pagos`, `/clientes/:id` |
| RF-26 | Anular pago con motivo obligatorio y autor | `POST /api/v1/payments/{id}/void` | `/pagos`, `/clientes/:id` |
| RF-27 | Generar recibo simple en PDF | `GET /api/v1/payments/{id}/receipt` | `/pagos`, `/clientes/:id` |
| RF-28 | Lista de morosos ordenados por días de atraso | `GET /api/v1/payments/morosos` | `/pagos` (pestaña Morosos) |
| RF-29 | Pagos adelantados o saldo a favor en renovación | `POST /api/v1/payments`, `POST /api/v1/subscriptions/{id}/renew` | `/pagos`, `/clientes/:id` |
| RF-30 | Registrar menú diario (entrada, fondo, bebida, postre) | `PUT /api/v1/menus/{menu_date}`, `GET /api/v1/menus/today` | `/menu` |
| RF-31 | Planificar menú de la semana | `GET /api/v1/menus/week`, `PUT /api/v1/menus/{menu_date}` | `/menu` |
| RF-32 | Copiar menú de semana anterior | `POST /api/v1/menus/copy-week` | `/menu` |
| RF-33 | Vista pública del menú + compartir WhatsApp | `GET /api/v1/public/menu/today` | `/menu-hoy` |
| RF-34 | Lista automática de entregas del día | `GET /api/v1/deliveries/daily` | `/entregas` |
| RF-35 | Marcar entregada / no entregada (motivo) / reprogramada | `PATCH /api/v1/deliveries/{id}` | `/entregas` |
| RF-36 | Ordenar entregas por zona o ruta | `GET /api/v1/deliveries/daily?zone=`, `PATCH /api/v1/deliveries/reorder` | `/entregas`, `/clientes` |
| RF-37 | Registrar hora de entrega | `PATCH /api/v1/deliveries/{id}` (`delivered_at`) | `/entregas` |
| RF-38 | Reponer o descontar días no entregados | `PATCH /api/v1/deliveries/{id}` (`non_delivery_policy`) + `business_settings` | `/entregas`, `/configuracion` |
| RF-39 | Historial de entregas por cliente y por fecha | `GET /api/v1/deliveries?client_id=&date_from=&date_to=` | `/entregas` (pestaña Historial), `/clientes/:id` |
| RF-40 | Aviso al admin de por vencer (3 días) y vencidas | `GET /api/v1/notifications` | `/` (Dashboard), campana header |
| RF-41 | Mensaje cobranza WhatsApp (`wa.me`) | `whatsapp_collection_url` en `/notifications`, `/payments/morosos`, `/clients/{id}` | `/pagos` (Morosos), `/`, `/clientes/:id` |
| RF-42 | Recordatorio renovación WhatsApp (`wa.me`) | `whatsapp_renewal_url` en `/notifications`, `/clients/{id}` | `/`, `/clientes/:id`, `/suscripciones` |
| RF-43 | Dashboard con 5 KPIs | `GET /api/v1/dashboard` | `/` |
| RF-44 | Gráfico de ingresos de los últimos 6 meses | `GET /api/v1/dashboard` (`income_last_6_months`) | `/` (Recharts BarChart/AreaChart) |
| RF-45 | Reporte de pagos por rango y método | `GET /api/v1/reports/payments` | `/reportes` |
| RF-46 | Reporte de deudas pendientes por cliente | `GET /api/v1/reports/debts` | `/reportes` |
| RF-47 | Reporte de entregas por periodo | `GET /api/v1/reports/deliveries` | `/reportes` |
| RF-48 | Exportar reportes a Excel (`.xlsx`) y PDF | `GET /api/v1/reports/{payments\|debts\|deliveries}?export=xlsx\|pdf` | `/reportes` |
| RF-49 | Datos del negocio usados en recibos | `GET/PUT /api/v1/business`, `POST/GET /api/v1/business/logo` | `/configuracion` |
| RF-50 | Registro de auditoría de pagos y suscripciones | `GET /api/v1/audit-logs` | `/configuracion` (pestaña Auditoría) |
| RF-51 | Copia de seguridad automática diaria | Scheduler en `lifespan` + `GET /api/v1/backups`, `POST /api/v1/backups/run` | `/configuracion` (pestaña Backups) |

### 13.2 Requisitos No Funcionales (5/5)

| RNF | Verificación Técnica |
|---|---|
| Responsive | Tailwind mobile-first, drawer móvil, tarjetas táctiles en `/entregas` y `/menu-hoy` |
| Rendimiento (< 3s) | SQLite WAL + índices + Vite bundle minificado + GZip |
| Seguridad | bcrypt coste 12, JWT + `user_sessions`, RBAC, lockout 5 intentos, SQLAlchemy parametrizado, validación Pydantic, HTTPS vía Caddy |
| Disponibilidad | `GET /health` -> `200 OK` verificando SQLite + Docker HEALTHCHECK |
| Idioma y formato | 100% español, `S/`, `dd/mm/yyyy`, `America/Lima` |

### 13.3 Reglas de Negocio Clave (6/6)

| Regla | Mecanismo en Backend |
|---|---|
| 1. Auto-vencimiento en fecha final | `sync_subscription_statuses`: `today_lima > end_date` -> `vencida`; `0..3` días -> `por_vencer` |
| 2. Suspendido o moroso fuera de entregas | `delivery_service.get_daily_deliveries` filtra `is_active`, no suspendido en fecha, no `moroso`, día de servicio válido y depura `pendiente` obsoletos |
| 3. `saldo = precio - suma(pagos no anulados)` | `calculate_pending_balance` en `Decimal(10, 2)` sobre `applied_amount` donde `is_voided=False` |
| 4. Pago anulado excluido de ingresos y saldos | `is_voided=True` excluido en `calculate_pending_balance`, Dashboard, Reportes; requiere `void_reason`, guarda `voided_by`/`voided_at` y auditoría |
| 5. Sobrepago genera saldo a favor | `applied = min(amount, pending)`, `credit_generated = amount - applied` sumado a `client.credit_balance`; aplicable en renovación (`RF-19`, `RF-29`) |
| 6. Días suspendidos extienden vencimiento | `suspend_subscription` cuenta días de servicio suspendidos y aplica `add_service_days(end_date, suspended_service_days, service_days)` |
