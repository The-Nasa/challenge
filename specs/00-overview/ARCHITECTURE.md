# Arquitectura General — TicketWave v2 (Microservicios Cloud-Native en EKS)

**Proyecto:** TicketWave — Plataforma de Eventos y Venta de Entradas con QR  
**Versión de Especificación:** 2.0.0  
**Rama de desarrollo:** `feat/v2-microservices-eks`  
**Zona horaria / Moneda / Formato:** `America/Lima` (UTC-5) · Soles (`S/`) · `dd/mm/yyyy`

---

## 1. Vista General del Sistema

TicketWave sigue una arquitectura de **4 microservicios independientes (FastAPI + Python 3.11+)** y **1 Frontend SPA mobile-first (React 18 + Vite + Tailwind + Nginx)**, expuestos bajo **una única URL pública** a través de un Gateway/Ingress unificado (Nginx en `docker-compose` local y NGINX Ingress Controller sobre Load Balancer en Amazon EKS).

```text
                        ┌──────────────────────────────────────────┐
                        │   URL Pública Única (Ingress / Gateway)  │
                        │      Local: http://localhost:8080        │
                        │      EKS:   http(s)://<LB-HOSTNAME>      │
                        └────────────────────┬─────────────────────┘
                                             │ (Sin reescrituras frágiles de path)
          ┌──────────────────┬───────────────┼───────────────┬──────────────────┐
          ▼                  ▼               ▼               ▼                  ▼
  ┌──────────────┐  ┌───────────────┐ ┌──────────────┐ ┌──────────────┐ ┌─────────────────────────┐
  │  frontend    │  │ auth-service  │ │events-service│ │tickets-service│ │payments-analytics-service│
  │  (Nginx SPA) │  │   :8000       │ │    :8000     │ │    :8000     │ │          :8000          │
  │  /           │  │ /api/auth/*   │ │/api/events/* │ │/api/tickets/*│ │   /api/payments/*       │
  └──────────────┘  └───────┬───────┘ └──────┬───────┘ └──────┬───────┘ └───────────┬─────────────┘
                            │                │                │                     │
                            ▼                ▼                ▼                     ▼
                      ┌──────────┐     ┌───────────┐    ┌────────────┐       ┌─────────────┐
                      │ auth_db  │     │ events_db │    │ tickets_db │       │ payments_db │
                      └──────────┘     └───────────┘    └────────────┘       └─────────────┘
                                  PostgreSQL 16 (Instancia multi-BD aislada por servicio)
```

---

## 2. Convención de Enrutamiento (Cero Path-Rewrites)

Para eliminar fragilidades entre `docker-compose` (Nginx) y Kubernetes (`NGINX Ingress Controller`), **cada microservicio monta directamente su prefijo público en FastAPI** y expone tanto las sondas raíz de Kubernetes como sus alias prefijados para verificación externa por la URL pública:

| Servicio | DNS Interno (Docker / K8s) | Puerto | Prefijo Público | Sondas Liveness / Readiness |
| :--- | :--- | :---: | :--- | :--- |
| `auth-service` | `http://auth-service:8000` | `8000` | `/api/auth/*` | `/healthz`, `/readyz`, `/api/auth/healthz`, `/api/auth/readyz` |
| `events-service` | `http://events-service:8000` | `8000` | `/api/events/*` | `/healthz`, `/readyz`, `/api/events/healthz`, `/api/events/readyz` |
| `tickets-service` | `http://tickets-service:8000` | `8000` | `/api/tickets/*` | `/healthz`, `/readyz`, `/api/tickets/healthz`, `/api/tickets/readyz` |
| `payments-analytics-service` | `http://payments-analytics-service:8000` | `8000` | `/api/payments/*` | `/healthz`, `/readyz`, `/api/payments/healthz`, `/api/payments/readyz` |
| `frontend` | `http://frontend:80` | `80` | `/` (fallback SPA) | `/healthz` |

### Reglas del Gateway / Ingress
1. `/api/auth` → `auth-service:8000` (`PathPrefix`, sin `rewrite-target`).
2. `/api/events` → `events-service:8000` (`PathPrefix`, sin `rewrite-target`).
3. `/api/tickets` → `tickets-service:8000` (`PathPrefix`, sin `rewrite-target`).
4. `/api/payments` → `payments-analytics-service:8000` (`PathPrefix`, sin `rewrite-target`).
5. `/` → `frontend:80` (Nginx sirve estáticos y `try_files $uri $uri/ /index.html` para React Router).
6. Límite de subida en Gateway/Ingress: `client_max_body_size 10m` (para portadas de eventos, vouchers y logo).

---

## 3. Contratos de Comunicación Inter-Servicio (HTTP/REST Interno)

Toda comunicación entre microservicios ocurre **exclusivamente por HTTP/REST** sobre DNS interno usando `httpx` con timeouts explícitos (`connect=3s`, `read=8s`), propagación del header `X-Request-ID` y autenticación interna obligatoria mediante el header `X-Internal-Token: ${INTERNAL_SERVICE_TOKEN}`.

### 3.1 Matriz de Llamadas Inter-Servicio

| Origen | Destino | Método y Ruta Interna | Propósito y Garantía |
| :--- | :--- | :--- | :--- |
| Todos los servicios | `auth-service` | `POST /api/auth/internal/sessions/validate` | Valida que el `jti` del JWT siga activo (no revocado por logout y no expirado por 30 min de inactividad) y actualiza `last_activity_at`. |
| Todos los servicios | `auth-service` | `POST /api/auth/internal/audit-logs` | Registra auditoría transversal (RF-08) de creación/edición/cancelación de eventos, check-ins, pagos y reembolsos. |
| `tickets-service` | `events-service` | `GET /api/events/internal/zones/{zone_id}` | Obtiene snapshot de evento y zona (título, fecha, recinto, precio vigente, `max_per_order`, estado). |
| `tickets-service` | `events-service` | `POST /api/events/internal/zones/{zone_id}/reserve` | Reserva atómica de cupos (`reserved_capacity += qty`) para una orden `pendiente_pago`; actualiza evento a `agotado` si el total disponible llega a 0. |
| `tickets-service` | `events-service` | `POST /api/events/internal/zones/{zone_id}/confirm-sale` | Convierte cupos reservados en vendidos (`reserved_capacity -= qty`, `sold_capacity += qty`) al confirmarse el pago. |
| `tickets-service` | `events-service` | `POST /api/events/internal/zones/{zone_id}/release` | Libera cupos por expiración (`reservation_expired`), cancelación (`reservation_cancelled`) o reembolso (`refund`, solo si el evento no está `finalizado`). Restaura `publicado` si estaba `agotado`. |
| `tickets-service` | `payments-analytics-service` | `POST /api/payments/internal/coupons/preview` | Valida un cupón al crear la orden y calcula el descuento snapshot sin consumir el uso todavía. |
| `tickets-service` | `payments-analytics-service` | `GET /api/payments/internal/settings` | Obtiene nombre comercial, RUC, logo, teléfono y dirección de la productora para incrustar en el PDF del ticket (RF-19, RF-31). |
| `payments-analytics-service` | `tickets-service` | `GET /api/tickets/internal/orders/{order_id}` | Consulta datos de la orden, monto esperado, expiración y propietario antes de registrar el pago. |
| `payments-analytics-service` | `tickets-service` | `POST /api/tickets/internal/orders/{order_id}/confirm-payment` | Marca orden `pagada`, confirma venta en `events-service` y emite los tickets individuales con código QR único. |
| `payments-analytics-service` | `tickets-service` | `POST /api/tickets/internal/orders/{order_id}/refund` | Cambia orden a `reembolsada`, invalida todos sus tickets QR y dispara liberación de cupos en `events-service` si el evento no ha finalizado. |
| `payments-analytics-service` | `tickets-service` | `GET /api/tickets/internal/attendance-report` | Obtiene detalle de asistentes y check-ins filtrados para exportación de reportes Excel/PDF (RF-30). |
| `payments-analytics-service` | `events-service` | `GET /api/events/internal/summary` | Obtiene eventos activos, aforo total y tasa de ocupación promedio para KPIs del dashboard (RF-28). |

### 3.2 Secuencia Crítica: Compra → Pago → Emisión QR → Check-In → Reembolso

1. **Reserva (RF-15, RF-16):** `frontend` → `POST /api/tickets/orders` → `tickets-service` llama `events-service` `/internal/zones/{zone_id}/reserve` (atómico) → crea orden `pendiente_pago` con `expires_at = now + 15 min` y snapshot inmutable de precio/evento/zona.
2. **Pago y Emisión (RF-18, RF-23):** `frontend` → `POST /api/payments` → `payments-analytics-service` consulta orden en `tickets-service`, valida monto exacto y cupón, registra pago `confirmado` → llama `tickets-service` `/internal/orders/{order_id}/confirm-payment` → `tickets-service` llama `events-service` `/internal/zones/{zone_id}/confirm-sale` y emite tickets con código único + QR → ambos registran auditoría en `auth-service`.
3. **Validación en Puerta (RF-21):** `frontend` (Validador) → `POST /api/tickets/checkin` → `tickets-service` ejecuta transición atómica `emitido -> usado` (si ya está `usado`, `reembolsado` o `cancelado`, retorna `409 Conflict` con detalle exacto) → registra auditoría en `auth-service`.
4. **Reembolso (RF-26):** `frontend` (Admin) → `POST /api/payments/{id}/refund` (motivo obligatorio) → `payments-analytics-service` marca pago `reembolsado` → llama `tickets-service` `/internal/orders/{order_id}/refund` → `tickets-service` invalida todos los QR y llama `events-service` `/internal/zones/{zone_id}/release` (`source="refund"`) → auditoría en `auth-service`.

---

## 4. Estrategia de Persistencia (Database-per-Service)

- **Motor en Docker / EKS:** PostgreSQL 16 (un `StatefulSet` con PVC GP3 en EKS; contenedor oficial `postgres:16-alpine` en `docker-compose.yml`).
- **Script de inicialización (`init-multi-db.sql`):** crea 4 bases de datos lógicas independientes:
  - `auth_db` (propiedad exclusiva de `auth-service`)
  - `events_db` (propiedad exclusiva de `events-service`)
  - `tickets_db` (propiedad exclusiva de `tickets-service`)
  - `payments_db` (propiedad exclusiva de `payments-analytics-service`)
- **Pruebas unitarias aisladas:** cada microservicio soporta `DATABASE_URL=sqlite:///:memory:` con `StaticPool` y `check_same_thread=False`, permitiendo ejecutar `pytest` en segundos sin dependencias externas.
- **Almacenamiento de archivos subidos:**
  - `events-service`: directorio configurable `UPLOAD_DIR` (default `/data/uploads/events`) para portadas de eventos.
  - `payments-analytics-service`: directorio configurable `UPLOAD_DIR` (default `/data/uploads/payments`) para comprobantes de pago y logo comercial.

---

## 5. Variables de Entorno Estándar por Microservicio

| Variable | Descripción | Obligatoria en |
| :--- | :--- | :--- |
| `SERVICE_NAME` | Nombre lógico del microservicio para logs JSON y probes | Todos |
| `DATABASE_URL` | Cadena SQLAlchemy exclusiva de su propia BD | Todos |
| `JWT_SECRET_KEY` | Clave simétrica HS256 compartida vía K8s Secret / `.env` (nunca hardcodeada) | Todos |
| `INTERNAL_SERVICE_TOKEN` | Token secreto para endpoints `/internal/*` vía `X-Internal-Token` | Todos |
| `AUTH_SERVICE_URL` | `http://auth-service:8000` | `events`, `tickets`, `payments` |
| `EVENTS_SERVICE_URL` | `http://events-service:8000` | `tickets`, `payments` |
| `TICKETS_SERVICE_URL` | `http://tickets-service:8000` | `payments` |
| `PAYMENTS_SERVICE_URL` | `http://payments-analytics-service:8000` | `tickets` |
| `SESSION_INACTIVITY_MINUTES` | Default `30` (RF-02) | `auth-service` |
| `RESERVATION_TTL_MINUTES` | Default `15` (RF-16) | `tickets-service` |
| `SESSION_VALIDATION_MODE` | `remote` (default en Docker/EKS) o `local_jwt_only` (solo unit tests aislados sin `auth-service`) | `events`, `tickets`, `payments` |

---

## 6. Flujo CI/CD y Despliegue en Amazon EKS (`us-east-2`)

1. **Capa 1 — Plataforma Terraform (`infra/terraform/platform/`):**
   - VPC, subnets públicas, IGW, Security Groups, clúster **Amazon EKS** (`us-east-2`, perfil `eks-admin`), Managed Node Group (`2 x t3.medium`), 5 repositorios **Amazon ECR** (`auth-service`, `events-service`, `tickets-service`, `payments-analytics-service`, `frontend`), **GitHub Actions OIDC Provider + IAM Role** y **NGINX Ingress Controller** (vía Helm provider).
2. **Capa 2 — Chart Helm (`k8s/helm/app-chart/`):**
   - Namespace `ticketwave`, Secrets, ConfigMaps, `StatefulSet` PostgreSQL multi-BD con PVC GP3, 5 `Deployments` + `Services (ClusterIP)` + `HPA` (para backend), probes `/healthz` y `/readyz`, e `Ingress` unificado.
3. **Pipeline GitHub Actions (`.github/workflows/ci-cd.yml`):**
   - **PR a `main`:** Harness (`--mode build`), matriz de unit tests + build frontend, `docker compose` E2E smoke test, `terraform fmt/validate` y `helm lint`.
   - **Merge / Dispatch:** OIDC a AWS → Build & Push ECR → `helm upgrade --install --wait` → Gate 3 remoto (`GET <URL>/api/<svc>/healthz` + `/readyz` + smoke E2E).
