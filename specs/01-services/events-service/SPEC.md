# Especificación de Microservicio — `events-service`

**Bounded Context:** Catálogo de Eventos, Recintos, Zonas y Control Atómico de Aforo  
**Prefijo Público:** `/api/events/*`  
**Base de Datos Exclusiva:** `events_db`  
**Requisitos Funcionales Cubiertos:** `RF-09`, `RF-10`, `RF-11`, `RF-12`, `RF-13`, `RF-14`

---

## 1. Responsabilidades de Dominio

1. **Gestión de Eventos (`RF-09`, `RF-11`, `RF-13`):**
   - `admin` y `organizador` crean eventos (`POST /api/events`) con:
     - `title`, `description`, `category` (`concierto`, `conferencia`, `teatro`, `deporte`, `feria`), `start_at`, `end_at`, `venue`, `address`, `city`, `cover_image_url` (opcional), `organizer_id` (en `organizador`, se fuerza al `user_id` autenticado; `admin` puede asignar un `organizer_id` específico o el suyo).
     - Validación temporal: `end_at > start_at`.
     - Estado inicial permitido: `borrador` (default) o `publicado`.
   - `organizador` solo puede editar, publicar, gestionar zonas o eliminar **sus propios eventos** (`organizer_id == current_user.id`); intentar operar sobre eventos de otro organizador retorna `403 Forbidden`.
   - `POST /api/events/{event_id}/cover`: carga de imagen de portada validada por magic bytes (PNG/JPEG/WEBP, máx. 5 MB), servida públicamente en `GET /api/events/media/{filename}`.
   - **Protección contra eliminación (`RF-13`):** `DELETE /api/events/{event_id}` verifica que la suma de `sold_capacity + reserved_capacity` en todas las zonas sea `0`. Si es `> 0`, retorna **`409 Conflict`** (`"No se puede eliminar un evento que ya tiene entradas vendidas o reservadas; cancele o cierre las ventas en su lugar"`).
2. **Zonas / Localidades y Edición de Precios (`RF-10`, `RF-12`):**
   - Un evento puede tener múltiples zonas (ej. `VIP`, `Preferencial`, `General`), cada una con:
     - `name` (único por evento), `price` (`NUMERIC(10,2)`, `>= 0.00`), `total_capacity` (`>= 1`), `max_per_order` (`>= 1` y `<= total_capacity`).
     - Contadores mantenidos atómicamente: `sold_capacity` (default `0`), `reserved_capacity` (default `0`), y campo derivado `available_capacity = total_capacity - sold_capacity - reserved_capacity`.
   - **Edición de precio sin afectar órdenes/tickets existentes (`RF-12`):** `PUT /api/events/{event_id}/zones/{zone_id}` actualiza `price` en `events_db.zones` únicamente para futuras órdenes; nunca modifica órdenes/tickets en `tickets-service`. Si se edita `total_capacity`, debe ser `>= sold_capacity + reserved_capacity` (si no, `409 Conflict`).
   - `DELETE /api/events/{event_id}/zones/{zone_id}` retorna `409 Conflict` si `sold_capacity > 0` o `reserved_capacity > 0`.
3. **Máquina de Estados del Evento (`RF-11`):**
   - Estados válidos: `borrador`, `publicado`, `agotado`, `finalizado`, `cancelado`.
   - Transiciones manuales permitidas vía `PATCH /api/events/{event_id}/status`:
     - `borrador` → `publicado` (requiere al menos 1 zona configurada con `total_capacity > 0`, si no `400 Bad Request`) o `cancelado`.
     - `publicado` → `finalizado`, `cancelado`, `borrador` (solo si `sold + reserved == 0`).
     - `agotado` → `finalizado`, `cancelado`.
     - `finalizado` y `cancelado` son estados terminales (cualquier intento de transición retorna `409 Conflict`).
   - **Transición automática a `agotado` (Regla de Negocio 1):**
     - Cada vez que una reserva/venta reduce el aforo, `events-service` calcula `total_available = sum(z.total_capacity - z.sold_capacity - z.reserved_capacity for z in event.zones)`.
     - Si el evento está `publicado` y `total_available == 0`, cambia automáticamente a `agotado` y emite auditoría `EVENT_SOLD_OUT`.
     - Si el evento está `agotado` y una liberación de reserva o reembolso vuelve `total_available > 0`, cambia automáticamente de vuelta a `publicado`.
4. **Catálogo Público sin Login (`RF-14`):**
   - `GET /api/events/public` (sin autenticación): lista eventos en estado `publicado` y `agotado` (excluye `borrador`, `cancelado` y `finalizado` por defecto). Soporta:
     - `search`: busca por título, ciudad o recinto (case-insensitive).
     - `city`: filtro por ciudad.
     - `category`: filtro por categoría.
     - `date_from`, `date_to`: filtro por rango de fecha (`start_at`).
   - `GET /api/events/public/{event_id}` (sin autenticación): devuelve detalle completo, zonas con `available_capacity` en tiempo real y `share_path: "/eventos/{event_id}"` para que el Frontend permita copiar el enlace directo (**sin integración WhatsApp**). Retorna `404` si el evento está en `borrador`.
5. **Control Atómico de Aforo — Endpoints Internos (`X-Internal-Token`):**
   - `POST /api/events/internal/zones/{zone_id}/reserve`:
     - Valida que el evento esté en estado `publicado` (si está `agotado`, `cancelado`, `finalizado` o `borrador`, retorna `409 Conflict`).
     - Valida `1 <= quantity <= zone.max_per_order` (si excede, `400 Bad Request`).
     - Ejecuta actualización SQL atómica condicional:
       ```sql
       UPDATE zones
       SET reserved_capacity = reserved_capacity + :qty
       WHERE id = :zone_id
         AND (total_capacity - sold_capacity - reserved_capacity) >= :qty
       ```
     - Si `rowcount == 0`, retorna **`409 Conflict`** (`"Aforo insuficiente en la zona seleccionada"`), garantizando **cero sobreventa bajo concurrencia**.
     - Recalcula el estado del evento (`publicado` → `agotado` si `total_available == 0`).
   - `POST /api/events/internal/zones/{zone_id}/confirm-sale`:
     - Ejecuta `UPDATE zones SET reserved_capacity = reserved_capacity - :qty, sold_capacity = sold_capacity + :qty WHERE id = :zone_id AND reserved_capacity >= :qty`.
   - `POST /api/events/internal/zones/{zone_id}/release`:
     - Recibe `{ "quantity": int, "order_id": int, "source": "reservation_expired" | "reservation_cancelled" | "refund" }`.
     - Si `source == "refund"`:
       - Si el evento está en estado `finalizado`, **NO** devuelve cupos (`released: false`, `reason: "event_finished"`), cumpliendo `RF-26`.
       - Si no está `finalizado`, ejecuta `UPDATE zones SET sold_capacity = CASE WHEN sold_capacity >= :qty THEN sold_capacity - :qty ELSE 0 END WHERE id = :zone_id`.
     - Si `source in ("reservation_expired", "reservation_cancelled")`:
       - Ejecuta `UPDATE zones SET reserved_capacity = CASE WHEN reserved_capacity >= :qty THEN reserved_capacity - :qty ELSE 0 END WHERE id = :zone_id`.
     - Si el evento estaba `agotado` y ahora tiene `total_available > 0`, lo restaura automáticamente a `publicado`.
   - `GET /api/events/internal/summary`: devuelve totales agregados para KPIs del dashboard en `payments-analytics-service`.

---

## 2. Llamadas Salientes

- `POST http://auth-service:8000/api/auth/internal/sessions/validate`: validación de sesión activa e inactividad (30 min) en endpoints autenticados.
- `POST http://auth-service:8000/api/auth/internal/audit-logs`: registro de auditoría en `EVENT_CREATED`, `EVENT_UPDATED`, `EVENT_STATUS_CHANGED`, `EVENT_DELETED`, `ZONE_UPDATED`.
