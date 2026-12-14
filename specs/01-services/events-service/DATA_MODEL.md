# Modelo de Datos — `events-service` (`events_db`)

**Base de Datos Exclusiva:** `events_db` (PostgreSQL 16 en Docker/EKS, SQLite `:memory:` en pruebas unitarias).  
**Propiedad:** Ningún otro microservicio puede conectarse ni consultar estas tablas.

---

## 1. Tabla `events`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador único del evento |
| `title` | `VARCHAR(180)` | `NOT NULL` | Título del evento |
| `description` | `TEXT` | `NOT NULL` | Descripción detallada |
| `category` | `VARCHAR(30)` | `NOT NULL` | Enum: `concierto`, `conferencia`, `teatro`, `deporte`, `feria` |
| `start_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha y hora de inicio (`America/Lima` / UTC) |
| `end_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha y hora de fin (`end_at > start_at`) |
| `venue` | `VARCHAR(160)` | `NOT NULL` | Nombre del recinto |
| `address` | `VARCHAR(250)` | `NOT NULL` | Dirección física |
| `city` | `VARCHAR(100)` | `NOT NULL` | Ciudad (ej. Lima, Arequipa, Cusco) |
| `cover_image_url` | `VARCHAR(300)` | `NULL` | Ruta relativa `/api/events/media/<uuid>.<ext>` o URL externa |
| `organizer_id` | `INTEGER` | `NOT NULL` | ID de usuario organizador (referencia lógica a `auth-service`, sin FK física) |
| `organizer_name` | `VARCHAR(150)` | `NOT NULL` | Snapshot del nombre del organizador |
| `status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'borrador'` | Enum: `borrador`, `publicado`, `agotado`, `finalizado`, `cancelado` |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de creación |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de última modificación |

**Índices:** `ix_events_status`, `ix_events_category`, `ix_events_city`, `ix_events_start_at`, `ix_events_organizer_id`.

---

## 2. Tabla `zones`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador único de la zona |
| `event_id` | `INTEGER` | `NOT NULL, FOREIGN KEY (events.id) ON DELETE CASCADE` | Evento al que pertenece |
| `name` | `VARCHAR(80)` | `NOT NULL` | Nombre de la zona (ej. VIP, Preferencial, General) |
| `price` | `NUMERIC(10, 2)` | `NOT NULL, CHECK (price >= 0)` | Precio unitario en soles (`S/`) |
| `total_capacity` | `INTEGER` | `NOT NULL, CHECK (total_capacity >= 1)` | Aforo total de la zona |
| `sold_capacity` | `INTEGER` | `NOT NULL, DEFAULT 0, CHECK (sold_capacity >= 0)` | Entradas vendidas confirmadas |
| `reserved_capacity` | `INTEGER` | `NOT NULL, DEFAULT 0, CHECK (reserved_capacity >= 0)` | Entradas retenidas por órdenes `pendiente_pago` (15 min) |
| `max_per_order` | `INTEGER` | `NOT NULL, DEFAULT 6, CHECK (max_per_order >= 1)` | Límite máximo de entradas por orden |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de creación |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de última actualización |

**Constraints adicionales:**
- `UNIQUE (event_id, name)` — no permite dos zonas con el mismo nombre en un mismo evento.
- Invariante garantizada por `UPDATE` atómico: `sold_capacity + reserved_capacity <= total_capacity`.
- Propiedad derivada expuesta en API: `available_capacity = total_capacity - sold_capacity - reserved_capacity`.

**Índices:** `ix_zones_event_id`.
