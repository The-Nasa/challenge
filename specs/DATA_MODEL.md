# Modelo de Datos, Máquinas de Estado y Reglas de Cálculo

## 1. Convenciones Generales de Base de Datos

- **Motor:** SQLite 3 con `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`, `PRAGMA busy_timeout = 5000`.
- **Montos monetarios:** Tipo `NUMERIC(10, 2)` en SQLAlchemy mapeado estrictamente a `decimal.Decimal` en Python (`ROUND_HALF_UP`, escala `0.01`). Nunca usar `float` en lógica financiera.
- **Fechas de negocio:** Tipo `DATE` (`YYYY-MM-DD`) interpretadas en zona horaria `America/Lima`.
- **Timestamps de auditoría y sesión:** Tipo `DATETIME` almacenados en UTC (`datetime.now(timezone.utc)`).
- **Eliminación lógica:** Clientes (`RF-08`), Usuarios (`RF-05`) y Planes (`RF-15`) nunca se borran físicamente (`DELETE`); se desactivan con `is_active = False` para preservar historial y referencias.

---

## 2. Esquema Entidad-Relación (Tablas y Constraints)

### 2.1 `users` (Módulo 1 — `RF-01`..`RF-06`)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Identificador único |
| `full_name` | `VARCHAR(120)` | `NOT NULL` | Nombre completo |
| `email` | `VARCHAR(180)` | `NOT NULL, UNIQUE, INDEX` | Correo en minúsculas (login) |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Hash `bcrypt` (coste 12) |
| `role` | `VARCHAR(20)` | `NOT NULL, CHECK(role IN ('admin','operador'))` | Rol RBAC |
| `is_active` | `BOOLEAN` | `NOT NULL, DEFAULT 1` | Usuario habilitado |
| `failed_login_attempts` | `INTEGER` | `NOT NULL, DEFAULT 0` | Contador de intentos fallidos (`RF-06`) |
| `locked_until` | `DATETIME` | `NULL` | Timestamp UTC de fin de bloqueo temporal (15 min) |
| `created_at` | `DATETIME` | `NOT NULL` | Fecha de creación UTC |
| `updated_at` | `DATETIME` | `NOT NULL` | Última actualización UTC |

### 2.2 `user_sessions` (Módulo 1 — `RF-02`)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `VARCHAR(36)` | `PK` | UUID v4 incluido como claim `sid` en JWT |
| `user_id` | `INTEGER` | `NOT NULL, FK -> users.id, INDEX` | Usuario dueño de la sesión |
| `created_at` | `DATETIME` | `NOT NULL` | Inicio de sesión UTC |
| `last_activity_at` | `DATETIME` | `NOT NULL` | Última petición autenticada UTC |
| `expires_at` | `DATETIME` | `NOT NULL, INDEX` | `last_activity_at + 30 min` (expiración por inactividad) |
| `revoked_at` | `DATETIME` | `NULL` | Timestamp UTC al hacer logout o reset de contraseña |

### 2.3 `password_reset_tokens` (Módulo 1 — `RF-03`)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Identificador único |
| `user_id` | `INTEGER` | `NOT NULL, FK -> users.id, INDEX` | Usuario solicitante |
| `token_hash` | `VARCHAR(64)` | `NOT NULL, UNIQUE, INDEX` | SHA-256 hex del token enviado |
| `expires_at` | `DATETIME` | `NOT NULL` | Validez 30 minutos desde creación |
| `used_at` | `DATETIME` | `NULL` | Marcado al consumirse (un solo uso) |
| `created_at` | `DATETIME` | `NOT NULL` | Creación UTC |

### 2.4 `clients` (Módulo 2 — `RF-07`..`RF-11`, `RF-29`, `RF-36`)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Identificador único |
| `full_name` | `VARCHAR(150)` | `NOT NULL, INDEX` | Nombres y apellidos |
| `dni` | `VARCHAR(8)` | `NOT NULL, UNIQUE, INDEX` | Exactamente 8 dígitos numéricos (`^\d{8}$`) |
| `phone` | `VARCHAR(9)` | `NOT NULL, UNIQUE, INDEX` | Exactamente 9 dígitos numéricos (`^\d{9}$`, Perú) |
| `address` | `VARCHAR(255)` | `NOT NULL` | Dirección de entrega |
| `reference` | `VARCHAR(255)` | `NOT NULL, DEFAULT ''` | Referencia de ubicación |
| `zone` | `VARCHAR(80)` | `NOT NULL, DEFAULT 'General', INDEX` | Zona / ruta para ordenar entregas (`RF-36`) |
| `route_order` | `INTEGER` | `NOT NULL, DEFAULT 0` | Orden de visita dentro de la zona (`RF-36`) |
| `email` | `VARCHAR(180)` | `NULL` | Correo electrónico opcional |
| `notes` | `TEXT` | `NOT NULL, DEFAULT ''` | Observaciones (alergias, "sin ají", etc.) |
| `credit_balance` | `NUMERIC(10, 2)` | `NOT NULL, DEFAULT 0.00, CHECK(credit_balance >= 0)` | Saldo a favor acumulado (`RF-29`, Regla 5, `RF-20`, `RF-38`) |
| `is_active` | `BOOLEAN` | `NOT NULL, DEFAULT 1, INDEX` | Soft-delete (`RF-08`) |
| `created_at` | `DATETIME` | `NOT NULL` | Creación UTC |
| `updated_at` | `DATETIME` | `NOT NULL` | Actualización UTC |

### 2.5 `plans` (Módulo 3 — `RF-12`..`RF-15`)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Identificador único |
| `name` | `VARCHAR(120)` | `NOT NULL, UNIQUE` | Nombre del plan (ej. "Almuerzo Mensual L-V") |
| `description` | `TEXT` | `NOT NULL, DEFAULT ''` | Descripción opcional |
| `price` | `NUMERIC(10, 2)` | `NOT NULL, CHECK(price > 0)` | Precio vigente del plan en `S/` |
| `duration_type` | `VARCHAR(20)` | `NOT NULL, CHECK(duration_type IN ('semanal','quincenal','mensual'))` | Duración del periodo |
| `service_days` | `VARCHAR(25)` | `NOT NULL, CHECK(service_days IN ('lunes_a_viernes','lunes_a_sabado'))` | Días de servicio (`RF-13`) |
| `included_meals` | `VARCHAR(150)` | `NOT NULL` | Comidas incluidas (ej. `"Solo almuerzo"`, `"Desayuno y almuerzo"`) |
| `is_active` | `BOOLEAN` | `NOT NULL, DEFAULT 1, INDEX` | Plan disponible para nuevas asignaciones (`RF-15`) |
| `created_at` | `DATETIME` | `NOT NULL` | Creación UTC |
| `updated_at` | `DATETIME` | `NOT NULL` | Actualización UTC |

### 2.6 `subscriptions` (Módulo 4 — `RF-16`..`RF-21`)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Identificador único |
| `client_id` | `INTEGER` | `NOT NULL, FK -> clients.id, INDEX` | Cliente suscrito |
| `plan_id` | `INTEGER` | `NOT NULL, FK -> plans.id, INDEX` | Plan de referencia |
| `plan_name_snapshot` | `VARCHAR(120)` | `NOT NULL` | Copia inmutable del nombre del plan |
| `duration_type_snapshot` | `VARCHAR(20)` | `NOT NULL` | Copia inmutable (`semanal` / `quincenal` / `mensual`) |
| `service_days_snapshot` | `VARCHAR(25)` | `NOT NULL` | Copia inmutable (`lunes_a_viernes` / `lunes_a_sabado`) |
| `included_meals_snapshot` | `VARCHAR(150)` | `NOT NULL` | Copia inmutable de comidas incluidas |
| `agreed_price` | `NUMERIC(10, 2)` | `NOT NULL, CHECK(agreed_price >= 0)` | Precio pactado al crear la suscripción (**inmune a `RF-14`**) |
| `total_service_days` | `INTEGER` | `NOT NULL, CHECK(total_service_days > 0)` | Total de días de servicio pactados (base para prorrateos y tarifa diaria) |
| `start_date` | `DATE` | `NOT NULL, INDEX` | Fecha de inicio (`America/Lima`) |
| `end_date` | `DATE` | `NOT NULL, INDEX` | Fecha final calculada automáticamente (y extendible por suspensiones/`reponer`) |
| `status` | `VARCHAR(20)` | `NOT NULL, INDEX, CHECK(status IN ('pendiente_pago','activa','por_vencer','vencida','suspendida','cancelada'))` | Estado actual (`RF-17`) |
| `notes` | `TEXT` | `NOT NULL, DEFAULT ''` | Notas internas (ej. cambio de plan / renovación) |
| `created_by` | `INTEGER` | `NULL, FK -> users.id` | Usuario que la creó |
| `created_at` | `DATETIME` | `NOT NULL` | Creación UTC |
| `updated_at` | `DATETIME` | `NOT NULL` | Actualización UTC |

> **Invariante `RF-21`:** Un cliente puede tener **como máximo 1** suscripción con `status IN ('pendiente_pago', 'activa', 'por_vencer', 'suspendida')` al mismo tiempo. Se valida transaccionalmente en la capa de servicio (y opcionalmente con índice único parcial SQLite `CREATE UNIQUE INDEX uq_client_live_subscription ON subscriptions(client_id) WHERE status IN ('pendiente_pago','activa','por_vencer','suspendida')`).

### 2.7 `subscription_suspensions` (Módulo 4 — `RF-18`, Regla 6)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Identificador único |
| `subscription_id` | `INTEGER` | `NOT NULL, FK -> subscriptions.id, INDEX` | Suscripción suspendida |
| `start_date` | `DATE` | `NOT NULL` | Inicio de suspensión (inclusive) |
| `end_date` | `DATE` | `NOT NULL` | Fin de suspensión (inclusive) |
| `reason` | `VARCHAR(255)` | `NOT NULL` | Motivo (viaje, enfermedad, etc.) |
| `suspended_service_days` | `INTEGER` | `NOT NULL, CHECK(suspended_service_days > 0)` | Días de servicio efectivos suspendidos |
| `previous_end_date` | `DATE` | `NOT NULL` | `end_date` antes de la extensión |
| `new_end_date` | `DATE` | `NOT NULL` | `end_date` después de reponer los días |
| `created_by` | `INTEGER` | `NULL, FK -> users.id` | Admin que registró la suspensión |
| `created_at` | `DATETIME` | `NOT NULL` | Creación UTC |

### 2.8 `payments` (Módulo 5 — `RF-22`..`RF-29`, Reglas 3, 4, 5)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Identificador único |
| `receipt_number` | `VARCHAR(30)` | `NOT NULL, UNIQUE, INDEX` | Correlativo legible `REC-000001` (`RF-27`) |
| `client_id` | `INTEGER` | `NOT NULL, FK -> clients.id, INDEX` | Cliente que paga |
| `subscription_id` | `INTEGER` | `NULL, FK -> subscriptions.id, INDEX` | Suscripción imputada (`NULL` si es pago adelantado puro `RF-29`) |
| `amount` | `NUMERIC(10, 2)` | `NOT NULL, CHECK(amount > 0)` | Monto total recibido del cliente en `S/` |
| `applied_amount` | `NUMERIC(10, 2)` | `NOT NULL, CHECK(applied_amount >= 0)` | Porción aplicada al saldo pendiente de `subscription_id` |
| `credit_generated` | `NUMERIC(10, 2)` | `NOT NULL, DEFAULT 0.00, CHECK(credit_generated >= 0)` | Excedente acreditado a `clients.credit_balance` (`amount - applied_amount`) |
| `payment_date` | `DATE` | `NOT NULL, INDEX` | Fecha del pago (`America/Lima`) |
| `method` | `VARCHAR(25)` | `NOT NULL, CHECK(method IN ('efectivo','yape','plin','transferencia','saldo_a_favor','prorrateo_plan'))` | Método de pago |
| `is_internal` | `BOOLEAN` | `NOT NULL, DEFAULT 0, INDEX` | `True` para `saldo_a_favor` y `prorrateo_plan` (no duplica ingresos de caja en Dashboard/Reportes) |
| `operation_number` | `VARCHAR(80)` | `NOT NULL, DEFAULT ''` | Número de operación / referencia |
| `voucher_path` | `VARCHAR(255)` | `NULL` | Nombre de archivo en `/data/uploads/vouchers/` (`RF-24`) |
| `notes` | `TEXT` | `NOT NULL, DEFAULT ''` | Notas adicionales |
| `is_voided` | `BOOLEAN` | `NOT NULL, DEFAULT 0, INDEX` | Pago anulado (`RF-26`, Regla 4) |
| `void_reason` | `VARCHAR(255)` | `NULL` | Motivo obligatorio cuando `is_voided = True` |
| `voided_by` | `INTEGER` | `NULL, FK -> users.id` | Usuario que anuló el pago |
| `voided_at` | `DATETIME` | `NULL` | Timestamp UTC de anulación |
| `created_by` | `INTEGER` | `NULL, FK -> users.id` | Usuario que registró el pago |
| `created_at` | `DATETIME` | `NOT NULL` | Creación UTC |

> **Invariante contable:** Para todo pago se cumple `amount == applied_amount + credit_generated`.

### 2.9 `daily_menus` (Módulo 6 — `RF-30`..`RF-33`)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Identificador único |
| `menu_date` | `DATE` | `NOT NULL, UNIQUE, INDEX` | Fecha del menú (`America/Lima`) |
| `entrada` | `VARCHAR(200)` | `NOT NULL` | Entrada del día |
| `plato_fondo` | `VARCHAR(200)` | `NOT NULL` | Plato de fondo |
| `bebida` | `VARCHAR(150)` | `NOT NULL` | Bebida |
| `postre` | `VARCHAR(150)` | `NOT NULL` | Postre |
| `notes` | `TEXT` | `NOT NULL, DEFAULT ''` | Notas opcionales del día |
| `created_by` | `INTEGER` | `NULL, FK -> users.id` | Admin que creó/editó |
| `created_at` | `DATETIME` | `NOT NULL` | Creación UTC |
| `updated_at` | `DATETIME` | `NOT NULL` | Actualización UTC |

### 2.10 `deliveries` (Módulo 7 — `RF-34`..`RF-39`)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Identificador único |
| `delivery_date` | `DATE` | `NOT NULL, INDEX` | Fecha de entrega (`America/Lima`) |
| `client_id` | `INTEGER` | `NOT NULL, FK -> clients.id, INDEX` | Cliente destinatario |
| `subscription_id` | `INTEGER` | `NOT NULL, FK -> subscriptions.id, INDEX` | Suscripción que respalda la entrega |
| `status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'pendiente', CHECK(status IN ('pendiente','entregada','no_entregada','reprogramada'))` | Estado de la entrega (`RF-35`) |
| `delivered_at` | `DATETIME` | `NULL` | Hora real de entrega (`RF-37`) |
| `failure_reason` | `VARCHAR(255)` | `NULL` | Motivo obligatorio si `status == 'no_entregada'` |
| `non_delivery_policy` | `VARCHAR(20)` | `NULL, CHECK(non_delivery_policy IS NULL OR non_delivery_policy IN ('reponer','descontar'))` | Política aplicada si no se entregó (`RF-38`) |
| `policy_applied` | `BOOLEAN` | `NOT NULL, DEFAULT 0` | Candado de idempotencia para `reponer`/`descontar` |
| `rescheduled_to_date` | `DATE` | `NULL` | Nueva fecha si `status == 'reprogramada'` |
| `zone_snapshot` | `VARCHAR(80)` | `NOT NULL, DEFAULT 'General'` | Zona de ruta del día (`RF-36`) |
| `route_order_snapshot` | `INTEGER` | `NOT NULL, DEFAULT 0` | Orden de ruta del día (`RF-36`) |
| `notes` | `TEXT` | `NOT NULL, DEFAULT ''` | Comentarios del repartidor |
| `updated_by` | `INTEGER` | `NULL, FK -> users.id` | Operador/Admin que actualizó |
| `created_at` | `DATETIME` | `NOT NULL` | Creación UTC |
| `updated_at` | `DATETIME` | `NOT NULL` | Actualización UTC |

> **Constraint único:** `UNIQUE(delivery_date, client_id)`.

### 2.11 `business_settings` (Módulo 10 — `RF-49`, `RF-38`)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `INTEGER` | `PK, CHECK(id = 1)` | Registro singleton (`id = 1`) |
| `business_name` | `VARCHAR(150)` | `NOT NULL, DEFAULT 'Mi Pensión de Comidas'` | Razón social / nombre comercial |
| `ruc` | `VARCHAR(11)` | `NULL` | RUC opcional (`^\d{11}$` si se ingresa) |
| `logo_path` | `VARCHAR(255)` | `NULL` | Nombre de archivo en `/data/uploads/logos/` |
| `phone` | `VARCHAR(20)` | `NOT NULL, DEFAULT ''` | Teléfono del negocio |
| `address` | `VARCHAR(255)` | `NOT NULL, DEFAULT ''` | Dirección física |
| `default_non_delivery_policy` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'reponer', CHECK(default_non_delivery_policy IN ('reponer','descontar'))` | Regla por defecto para `RF-38` |
| `updated_at` | `DATETIME` | `NOT NULL` | Actualización UTC |

### 2.12 `audit_logs` (Módulo 10 — `RF-50`)
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Identificador único |
| `entity_type` | `VARCHAR(40)` | `NOT NULL, INDEX` | `'payment'`, `'subscription'`, `'client'`, `'plan'`, `'delivery'`, `'user'`, `'business'`, `'backup'` |
| `entity_id` | `INTEGER` | `NULL, INDEX` | ID del registro afectado |
| `action` | `VARCHAR(50)` | `NOT NULL, INDEX` | `'CREATE'`, `'UPDATE'`, `'VOID'`, `'SUSPEND'`, `'RENEW'`, `'CHANGE_PLAN'`, `'CANCEL'`, `'ACTIVATE'`, `'DEACTIVATE'`, `'BACKUP_RUN'` |
| `user_id` | `INTEGER` | `NULL, FK -> users.id, INDEX` | Usuario ejecutor (`NULL` si proceso automático del sistema) |
| `user_email` | `VARCHAR(180)` | `NOT NULL, DEFAULT 'system'` | Snapshot del correo del usuario |
| `details_json` | `TEXT` | `NOT NULL, DEFAULT '{}'` | JSON con valores relevantes (antes/después, montos, motivo) |
| `created_at` | `DATETIME` | `NOT NULL, INDEX` | Timestamp UTC del evento |

---

## 3. Máquinas de Estado Explícitas

### 3.1 Estados de Suscripción (`RF-17`)

Estados válidos: `pendiente_pago`, `activa`, `por_vencer`, `vencida`, `suspendida`, `cancelada`.

```mermaid
stateDiagram-v2
    [*] --> pendiente_pago: Asignar plan (pending_balance > 0)
    [*] --> activa: Asignar plan / Renovar cubierto 100% por credit_balance

    pendiente_pago --> activa: Pago completo (pending_balance == 0) y dias_restantes > 3
    pendiente_pago --> por_vencer: Pago completo y 0 <= dias_restantes <= 3
    pendiente_pago --> vencida: today_lima > end_date (Regla 1)
    pendiente_pago --> cancelada: Cancelacion manual

    activa --> por_vencer: 0 <= (end_date - today_lima).days <= 3
    activa --> vencida: today_lima > end_date (Regla 1)
    activa --> suspendida: Suspension activa cubre today_lima (RF-18)
    activa --> pendiente_pago: Anulacion de pago genera pending_balance > 0 (RF-26)
    activa --> cancelada: Cancelacion manual o Cambio de plan (RF-20)

    por_vencer --> activa: Extension de end_date (suspension o reponer) hace dias_restantes > 3
    por_vencer --> vencida: today_lima > end_date (Regla 1)
    por_vencer --> suspendida: Suspension activa cubre today_lima (RF-18)
    por_vencer --> pendiente_pago: Anulacion de pago genera pending_balance > 0 (RF-26)
    por_vencer --> cancelada: Cancelacion manual, Cambio de plan (RF-20) o Renovacion anticipada (RF-19)

    suspendida --> activa: Fin de suspension y pending_balance == 0 y dias_restantes > 3
    suspendida --> por_vencer: Fin de suspension y pending_balance == 0 y 0 <= dias_restantes <= 3
    suspendida --> pendiente_pago: Fin de suspension y pending_balance > 0
    suspendida --> vencida: today_lima > end_date
    suspendida --> cancelada: Cancelacion manual

    vencida --> [*]: Terminal (para continuar se crea nueva via RF-19)
    cancelada --> [*]: Terminal
```

### 3.2 Estados de Entrega (`RF-35`)

Estados válidos: `pendiente`, `entregada`, `no_entregada`, `reprogramada`.

- Toda entrega generada automáticamente inicia en `pendiente`.
- Transiciones permitidas:
  - `pendiente -> entregada` (registra `delivered_at`).
  - `pendiente -> no_entregada` (requiere `failure_reason`; aplica política `reponer` o `descontar` una sola vez vía `policy_applied = True`).
  - `pendiente -> reprogramada` (registra `rescheduled_to_date`, por defecto siguiente día de servicio).
  - `reprogramada -> entregada` o `reprogramada -> no_entregada`.
  - Si una entrega ya tiene `policy_applied == True`, no se puede re-aplicar la política de reposición/descuento (idempotencia garantizada).

---

## 4. Fórmulas Matemáticas Exactas y Reglas de Negocio Clave

### 4.1 Calendario de Días de Servicio (`RF-13`, `RF-16`)
- Definición de días de la semana (`date.weekday()`, Lunes=`0` .. Domingo=`6`):
  - `lunes_a_viernes`: `{0, 1, 2, 3, 4}` (5 días/semana)
  - `lunes_a_sabado`: `{0, 1, 2, 3, 4, 5}` (6 días/semana)
- Cantidad total de días de servicio por plan (`total_service_days`):
  | `duration_type` | `lunes_a_viernes` | `lunes_a_sabado` |
  |---|---|---|
  | `semanal` | `5` días | `6` días |
  | `quincenal` | `10` días | `12` días |
  | `mensual` | `20` días | `24` días |
- Función `calculate_end_date(start_date, total_service_days, service_days)`:
  - Avanza día por día desde `d = start_date` contando únicamente los días donde `d.weekday() in allowed_weekdays`.
  - Retorna el día `d` en el cual el contador alcanza `total_service_days`.
  - Ejemplo: `start_date = 2026-06-01` (lunes), `semanal`, `lunes_a_viernes` (`5` días) -> días `Jun 1, 2, 3, 4, 5` -> `end_date = 2026-06-05`.
- Función `add_service_days(base_date, n, service_days)`:
  - Avanza desde `d = base_date + 1 día` sumando los días donde `d.weekday() in allowed_weekdays` hasta completar `n` días. Retorna ese día `d`.
- Función `count_service_days(from_date, to_date, service_days)`:
  - Si `to_date < from_date`, retorna `0`.
  - Retorna la cantidad de días `d` en `[from_date, to_date]` (ambos inclusive) tales que `d.weekday() in allowed_weekdays`.

### 4.2 Regla de Negocio 1 — Auto-vencimiento y Estado `por_vencer`
La función `sync_subscription_statuses(db, today_lima)` se ejecuta antes de lecturas críticas (suscripciones, entregas, morosos, notificaciones, dashboard) y al inicio de cada día:
1. Para cada suscripción con `status NOT IN ('vencida', 'cancelada')`:
   - Si `today_lima > sub.end_date`: `sub.status = 'vencida'`.
   - En caso contrario:
     - Verificar si existe una suspensión en `subscription_suspensions` para `sub.id` con `susp.start_date <= today_lima <= susp.end_date`:
       - Si existe: `sub.status = 'suspendida'`.
       - Si no existe:
         - Recalcular `pending = calculate_pending_balance(db, sub)`.
         - Si `pending > Decimal("0.00")`: `sub.status = 'pendiente_pago'`.
         - Else si `0 <= (sub.end_date - today_lima).days <= 3`: `sub.status = 'por_vencer'`.
         - Else: `sub.status = 'activa'`.

### 4.3 Regla de Negocio 3 y 4 — Saldo Pendiente y Exclusión de Pagos Anulados
Para una suscripción `sub`:
```python
valid_applied_sum = SUM(
    p.applied_amount
    for p in sub.payments
    if p.is_voided is False
)  # Decimal("0.00") si no hay pagos
pending_balance = max(Decimal("0.00"), sub.agreed_price - valid_applied_sum)
```
Para ingresos monetarios (Dashboard `RF-43`, Gráfico 6 meses `RF-44`, Reporte de pagos `RF-45`):
```python
cash_revenue = SUM(
    p.amount
    for p in payments
    if p.is_voided is False and p.is_internal is False
)
```
- **Regla 4 garantizada:** Todo pago con `is_voided == True` queda excluido tanto de `valid_applied_sum` (restaurando la deuda pendiente y revirtiendo a `pendiente_pago` si corresponde) como de `cash_revenue`. Requiere `void_reason` (mín. 3 caracteres), registra `voided_by`, `voided_at` y genera entrada en `audit_logs`.

### 4.4 Regla de Negocio 5 — Sobrepago, Saldo a Favor y Pagos Adelantados (`RF-23`, `RF-25`, `RF-29`)
Al registrar un pago real de `amount > Decimal("0.00")` para un `client`:
1. **Con suscripción objetivo (o suscripción viva del cliente con `pending_balance > 0`):**
   - `applied_amount = min(amount, pending_balance)`
   - `credit_generated = amount - applied_amount`
   - Si `credit_generated > 0`: `client.credit_balance += credit_generated`
   - Se persiste el pago (`is_internal = False`).
   - Se recalcula `new_pending_balance = calculate_pending_balance(db, sub)`.
   - Si `new_pending_balance == Decimal("0.00")` y `sub.status == 'pendiente_pago'`: se sincroniza `sub` activándola automáticamente (`activa` o `por_vencer` según `end_date`) (`RF-25`).
2. **Pago adelantado sin deuda pendiente (`RF-29`):**
   - `subscription_id = None` (o la suscripción indicada ya tiene `pending_balance == 0`).
   - `applied_amount = Decimal("0.00")`, `credit_generated = amount`.
   - `client.credit_balance += amount`.
3. **Aplicación automática de `credit_balance` al crear o renovar una suscripción (`RF-16`, `RF-19`, `RF-29`):**
   - Si `apply_credit = True` (por defecto `True` en renovación `RF-19` y configurable en nueva suscripción) y `client.credit_balance > 0`:
     - `credit_to_apply = min(client.credit_balance, new_sub.agreed_price)`
     - `client.credit_balance -= credit_to_apply`
     - Se registra pago interno (`method = 'saldo_a_favor'`, `is_internal = True`, `amount = credit_to_apply`, `applied_amount = credit_to_apply`, `credit_generated = 0`).
     - Si `credit_to_apply == new_sub.agreed_price`: `new_sub` nace inmediatamente en `activa` (o `por_vencer`).
4. **Anulación de un pago con `credit_generated > 0` (`RF-26`):**
   - Si `client.credit_balance < payment.credit_generated`, se rechaza con `409 Conflict` (`"El saldo a favor generado por este pago ya fue utilizado en otra suscripción"`).
   - Caso contrario, se descuenta `client.credit_balance -= payment.credit_generated`, se marca `is_voided = True` y se re-sincroniza la suscripción.

### 4.5 Regla de Negocio 6 — Suspensión y Extensión de Vencimiento (`RF-18`)
Al suspender una suscripción (`status IN ('activa', 'por_vencer')`) con rango `[susp_start, susp_end]` (ambos inclusive):
1. Validar `susp_start <= susp_end`, `susp_start >= sub.start_date`, `susp_start <= sub.end_date`, y que no se solape con otra suspensión existente de la misma suscripción.
2. Calcular días efectivos de servicio suspendidos:
   `suspended_service_days = count_service_days(susp_start, min(susp_end, sub.end_date), sub.service_days_snapshot)`
   (Si es `0`, rechazar con `400 Bad Request`).
3. Calcular nueva fecha final:
   `previous_end_date = sub.end_date`
   `new_end_date = add_service_days(previous_end_date, suspended_service_days, sub.service_days_snapshot)`
   `sub.end_date = new_end_date`
4. Guardar registro en `subscription_suspensions` y ejecutar `sync_subscription_statuses(db, today_lima)` (si `susp_start <= today_lima <= susp_end`, pasa inmediatamente a `suspendida`).

### 4.6 Definición Exacta de Cliente `moroso` (`RF-09`, `RF-28`, `RF-43`, Regla 2)
Tras ejecutar `sync_subscription_statuses(db, today_lima)`, un cliente activo (`client.is_active == True`) es **moroso** si y solo si cumple al menos una de estas condiciones:
1. Tiene al menos una suscripción con `status != 'cancelada'` cuyo `pending_balance > Decimal("0.00")`.
2. Su suscripción más reciente con `status != 'cancelada'` (ordenada por `id DESC`) tiene `status == 'vencida'`.

**Cálculo de `days_overdue` (días de atraso para ordenar `RF-28` de mayor a menor):**
- Si tiene suscripción con `status == 'vencida'` (sin otra suscripción viva posterior): `max(1, (today_lima - sub.end_date).days)`.
- Si tiene suscripción con `pending_balance > 0` y aún no vencida: `max(0, (today_lima - sub.start_date).days)`.
- Si cumple ambas (ej. vencida y con saldo pendiente), se toma el máximo de días de atraso.

### 4.7 Regla de Negocio 2 — Elegibilidad de Lista de Entregas Diarias (`RF-34`)
Un cliente aparece en la lista automática de entregas para `target_date` si y solo si cumple **TODAS** las condiciones:
1. `client.is_active == True`.
2. Posee una suscripción `sub` con `sub.status IN ('activa', 'por_vencer')` y `sub.start_date <= target_date <= sub.end_date`.
3. `target_date.weekday()` pertenece a `sub.service_days_snapshot` (`lunes_a_viernes` o `lunes_a_sabado`).
4. NO existe ninguna fila en `subscription_suspensions` para `sub.id` donde `susp.start_date <= target_date <= susp.end_date`.
5. `is_moroso(db, client, today_lima) == False` (sin deuda pendiente ni suscripción vencida sin renovar).

> Si existía una entrega en estado `pendiente` para `target_date` de un cliente que acaba de ser suspendido, desactivado o volvió a ser moroso (ej. por anulación de pago), el servicio remueve esa fila `pendiente` antes de retornar la lista, garantizando que **nunca** aparezca un cliente suspendido o moroso.

### 4.8 Política de Día No Entregado (`RF-38`)
Al marcar una entrega como `no_entregada` (con `failure_reason` obligatorio y `policy_applied == False`):
- Se usa `policy = payload.non_delivery_policy or business_settings.default_non_delivery_policy` (`'reponer'` por defecto).
- **Si `policy == 'reponer'`:**
  - `sub.end_date = add_service_days(sub.end_date, 1, sub.service_days_snapshot)`
  - Re-sincronizar estado de `sub` (si tenía 3 días y ahora 4, vuelve de `por_vencer` a `activa`).
- **Si `policy == 'descontar'`:**
  - `daily_rate = (sub.agreed_price / Decimal(sub.total_service_days)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)`
  - `client.credit_balance += daily_rate`
- Marcar `delivery.non_delivery_policy = policy`, `delivery.policy_applied = True` y registrar evento en `audit_logs`.

### 4.9 Cambio de Plan a Mitad del Periodo (`RF-20`)
Al cambiar la suscripción `current` (`status IN ('activa', 'por_vencer')`) a `new_plan` (`is_active == True`, `new_plan.id != current.plan_id`):
1. `remaining_days = count_service_days(today_lima, current.end_date, current.service_days_snapshot)` (mínimo `1`; si `remaining_days == 0`, rechazar con `400 Bad Request`).
2. `old_daily_rate = current.agreed_price / Decimal(current.total_service_days)`
3. `unused_value = (old_daily_rate * Decimal(remaining_days)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)`
   (acotado a `min(unused_value, valid_applied_sum_of_current)`).
4. `new_plan_full_days = plan_total_service_days(new_plan.duration_type, new_plan.service_days)`
5. `new_prorated_cost = ((new_plan.price / Decimal(new_plan_full_days)) * Decimal(remaining_days)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)`
6. `difference = new_prorated_cost - unused_value`:
   - `current.status = 'cancelada'` (nota: `"Cambio de plan a {new_plan.name}"`).
   - Se crea `new_sub` con `start_date = today_lima`, `total_service_days = remaining_days`, `end_date = calculate_end_date(today_lima, remaining_days, new_plan.service_days)`, `agreed_price = new_prorated_cost`.
   - **Si `difference > 0` (upgrade):**
     - Pago interno `prorrateo_plan` por `unused_value` aplicado a `new_sub`.
     - Si `client.credit_balance > 0`: `credit_used = min(client.credit_balance, difference)`, descontado de `credit_balance` con pago interno `saldo_a_favor`.
     - `amount_to_pay = difference - credit_used`. Si `amount_to_pay == 0` -> `new_sub` queda `activa`/`por_vencer`; si `> 0` -> `pendiente_pago`.
   - **Si `difference < 0` (downgrade):**
     - `credit_generated = abs(difference)` se suma a `client.credit_balance`.
     - Pago interno `prorrateo_plan` por `new_prorated_cost` aplicado a `new_sub` -> `pending_balance == 0` -> `new_sub` queda `activa`/`por_vencer`.
   - **Si `difference == 0`:**
     - Pago interno `prorrateo_plan` por `new_prorated_cost` -> `new_sub` queda `activa`/`por_vencer`.

### 4.10 Renovación con Un Clic (`RF-19`)
Al invocar `POST /api/v1/subscriptions/{id}/renew`:
- Permitido cuando `source.status IN ('vencida', 'por_vencer', 'cancelada')` y `source.plan.is_active == True`.
- Si `source.status == 'por_vencer'`:
  - Requiere que `pending_balance(source) == 0`.
  - Se calculan `carried_days = count_service_days(today_lima, source.end_date, source.service_days_snapshot)` (días que faltaban disfrutar).
  - `source.status = 'cancelada'` (nota `"Renovada anticipadamente"`).
  - `new_sub.start_date = today_lima`, `new_sub.total_service_days = plan_days + carried_days`, `new_sub.end_date = add_service_days(source.end_date, plan_days, plan.service_days)`, `new_sub.agreed_price = plan.price`.
- Si `source.status IN ('vencida', 'cancelada')`:
  - Validar que el cliente no tenga otra suscripción viva (`RF-21`).
  - `new_sub.start_date = payload.start_date or today_lima`, `new_sub.total_service_days = plan_days`, `new_sub.end_date = calculate_end_date(new_sub.start_date, plan_days, plan.service_days)`, `new_sub.agreed_price = plan.price`.
- En ambos casos, si `client.credit_balance > 0`, se aplica automáticamente (`RF-29`) hasta cubrir `agreed_price`, activando `new_sub` automáticamente si queda en `pending_balance == 0`.
