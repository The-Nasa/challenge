# Plan Maestro v2 — Spec-to-URL Cloud-Native (Microservicios + Harness Engineering + SDD + Terraform + EKS + CI/CD)

Este documento define la arquitectura, el flujo de ingeniería y el plan de ejecución para construir la **versión 2 del Challenge Spec-to-URL** bajo prácticas profesionales de nube y microservicios.

> **Regla de oro del challenge:** El usuario entrega únicamente un archivo `funcionalidades.md` y recibe al final una **URL pública verificada en AWS**. Todo el proceso interno (especificaciones ejecutables, construcción paralela de microservicios, validación con Harness QA, CI/CD y despliegue en Kubernetes/EKS) ocurre de forma autónoma y trazable.

---

## 1. Decisiones Acordadas

1. **Nueva aplicación seleccionada (`funcionalidades.md`):** **TicketWave** — Plataforma de Eventos y Venta de Entradas con QR (Opción A, 31 RFs en 4 microservicios + Frontend, compartir eventos por enlace).
2. **Specs modulares + Task Harness en Markdown (`specs/`):** Las especificaciones NO van en un solo `.md` gigante; se organizan en carpetas por dominio y por microservicio (`00-overview/`, `01-services/<servicio>/`, `02-qa/`) junto con tableros de tareas con checklists (`03-tasks/*.tasks.md`) controlados por el Harness.
3. **Infraestructura AWS EKS real y reproducible:** Aprovisionaremos un clúster **Amazon EKS real** en `us-east-2` (perfil `eks-admin`), validaremos el despliegue completo de punta a punta, lo **destruiremos** al finalizar las pruebas para evitar cobros, y dejaremos un **runbook 100% automatizado** para volver a levantarlo antes de la presentación.
4. **Estrategia Git profesional (Branch + PR):** Todo el trabajo v2 se desarrolla en la rama **`feat/v2-microservices-eks`** dentro del mismo repositorio (`https://github.com/The-Nasa/challenge.git`), manteniendo intacta la v1 en `main` hasta aprobar el **Pull Request** con todos los checks de CI en verde.

---

## 2. Arquitectura End-to-End (Los 8 Pilares Integrados)

```text
[funcionalidades.md]  (Única entrada del usuario)
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 1. SPEC-DRIVEN DEVELOPMENT (SDD) — Fuente única de verdad               │
│    Agente spec-architect descompone en Bounded Contexts (Microservicios)│
│    y genera contratos ejecutables:                                      │
│    • OpenAPI 3.1 por servicio (specs/contracts/*.openapi.yaml)          │
│    • Esquemas de BD aislados por servicio (Database-per-Service)        │
│    • Escenarios de aceptación y reglas de negocio (specs/acceptance/)   │
└───────────────────────────────┬─────────────────────────────────────────┘
                                ▼ [Gate 1: Contratos OpenAPI válidos]
┌─────────────────────────────────────────────────────────────────────────┐
│ 2. ORQUESTACIÓN DE AGENTES + HARNESS ENGINEERING                        │
│    Orquestador dispara builders en paralelo (1 por microservicio + UI). │
│    El HARNESS (entorno determinista de control) ejecuta en cada cambio: │
│    • Validación de conformidad OpenAPI (código == contrato)             │
│    • Reglas de aislamiento (cero imports cruzados entre microservicios) │
│    • Linters + escaneo de secretos + pruebas unitarias y de contrato    │
│    • Integración multi-servicio con docker-compose + E2E                │
│    • Bucle cerrado de auto-reparación (Self-Healing Loop, máx 5 ciclos) │
└───────────────────────────────┬─────────────────────────────────────────┘
                                ▼ [Gate 2: Harness 100% PASS en Docker]
┌─────────────────────────────────────────────────────────────────────────┐
│ 3. CI/CD (GitHub Actions — PR & Merge a main)                           │
│    [CI] Matriz paralela por microservicio: Harness + Tests + Build      │
│    [CD] Autenticación OIDC → Push imágenes a Amazon ECR                 │
│         → Helm upgrade --install --wait en Amazon EKS                   │
│         → Smoke test E2E contra la URL real del Ingress                 │
└───────────────────────────────┬─────────────────────────────────────────┘
                                ▼ [Gate 3: Rollout + /health 200 OK]
┌─────────────────────────────────────────────────────────────────────────┐
│ 4. AWS + TERRAFORM + KUBERNETES (EKS) — Orquestación en Producción      │
│    Terraform aprovisiona VPC + EKS + Node Group + ECR + OIDC + S3.      │
│    Kubernetes orquesta Pods, Services (ClusterIP), Probes (/healthz,    │
│    /readyz), HPA, Secrets/ConfigMaps e Ingress unificado.               │
└───────────────────────────────┬─────────────────────────────────────────┘
                                ▼
              [URL Pública Única Verificada (Ingress/ALB)]
         (/ -> frontend, /api/<svc>/* -> microservicio destino)
```

---

## 3. Cómo se Aplica Cada Pilar en el Proyecto

### 3.1 Spec-Driven Development (SDD) — Specs Modulares por Carpeta
- **Principio:** Ningún agente escribe código sin especificaciones formales, granulares y verificables por máquina. En lugar de un único `.md` gigante (que genera pérdida de contexto), cada servicio tiene su propia carpeta:
- **Artefactos organizados en `specs/`:**
  - `specs/00-overview/`: `ARCHITECTURE.md`, `DOMAINS_AND_BOUNDARIES.md`, `SECURITY_AND_NFR.md`.
  - `specs/01-services/<servicio>/`: cada microservicio (`auth-service`, `events-service`, `tickets-service`, `payments-analytics-service`) tiene su propio `SPEC.md`, `DATA_MODEL.md` y `openapi.yaml` (OpenAPI 3.1 ejecutable). `frontend/` tiene `UI_SPEC.md` y `API_INTEGRATION.md`.
  - `specs/02-qa/`: `TEST_PLAN.md` y `ACCEPTANCE_TESTS.yaml` (casos ejecutables para las 7 reglas de negocio clave).
  - `specs/03-tasks/`: `MASTER_BOARD.md` y un archivo `<modulo>.tasks.md` por microservicio/capa con checklists (`[ ]` pendiente, `[/]` en progreso, `[x]` verificado) para trazabilidad viva del progreso.

### 3.2 Microservicios (Patrón Golden Template)
- **Cantidad óptima:** **4 microservicios de dominio + 1 Frontend SPA**, todos siguiendo una plantilla estándar para que los agentes construyan rápido y sin errores:
  - Cada microservicio tiene su propio `Dockerfile`, `requirements.txt` (o `package.json`), tests unitarios, endpoints `/healthz` (liveness) y `/readyz` (readiness con check de BD), y su propia base de datos lógica aislada.
  - Comunicación interna por HTTP/REST usando DNS interno de Kubernetes (`http://<servicio>:8000`) con JWT propagado y timeouts explícitos.
  - Un único **Ingress** expone todo bajo **una sola URL pública** sin problemas de CORS.

### 3.3 Harness Engineering (Dos Mitades Complementarias)
- **Principio:** En lugar de confiar ciegamente en prompts, se construye un **arnés completo** alrededor de los agentes IA compuesto por dos mitades:
  - **Mitad A — Harness de Estado y Tareas (Externalized State):** Specs modulares por carpeta (`specs/00-overview`, `01-services`, `02-qa`), checklists vivos en Markdown (`specs/03-tasks/*.tasks.md`) y reglas en `AGENTS.md`. Permite retomar trabajo sin perder contexto, coordinar múltiples agentes en paralelo y auditar qué está hecho (`[x]`) y qué falta (`[ ]`).
  - **Mitad B — Harness de Verificación Determinista (`harness/`):** Scripts automáticos que obligan a que ningún `[x]` sea mentira:
    1. **Contract Validator (`check_openapi.py`):** compara el OpenAPI generado en tiempo de ejecución por cada microservicio contra `specs/01-services/<servicio>/openapi.yaml`.
    2. **Boundary Guard (`check_boundaries.py`):** verifica que ningún microservicio importe código o acceda directamente a tablas/BD de otro microservicio.
    3. **Task & Gate Guard (`check_tasks.py`):** audita los checklists en `specs/03-tasks/*.tasks.md`, calcula el porcentaje real de avance y bloquea el cierre de Gate si quedan tareas obligatorias sin completar.
    4. **Security & Secret Scan (`check_secrets.py`):** bloquea claves AWS, secretos JWT o contraseñas hardcodeadas.
    5. **Multi-Service QA Runner (`run_harness.py`):** levanta todo el ecosistema con `docker compose` (4 microservicios + PostgreSQL multi-DB + Frontend + Gateway Nginx), ejecuta pruebas unitarias, de contrato, de integración y E2E, y genera un reporte estructurado para el bucle de auto-reparación.

### 3.4 Orquestación en Dos Niveles
- **Nivel 1 — Orquestación de Agentes (Build Time):**
  - `spec-architect`: genera el paquete SDD completo.
  - `service-builders` (paralelos, 1 por microservicio) + `frontend-builder`: implementan respetando el contrato OpenAPI.
  - `qa-harness-agent`: ejecuta el Harness completo y coordina el fix-loop.
  - `platform-infra-agent`: gestiona Terraform, Helm/K8s, CI/CD y verificación remota.
- **Nivel 2 — Orquestación de Contenedores (Run Time):**
  - **Kubernetes (Amazon EKS)** gestiona ciclo de vida, auto-curación de pods (`livenessProbe`), tráfico cero-downtime (`readinessProbe` + rolling updates), escalado (`HPA`) y enrutamiento por path (`Ingress`).

### 3.5 Terraform (IaC en 2 Capas para Máxima Agilidad)
Separamos Terraform en **dos capas** (práctica real de Platform Engineering):
- **Capa 1 (`infra/terraform/platform/`):**
  - VPC (subnets públicas y privadas + IGW/NAT económico o nodos en subnets públicas con SG estricto para minimizar costo en demo).
  - **Amazon EKS** (`us-east-2`) + Managed Node Group (`2 x t3.medium`).
  - **Amazon ECR** (1 repositorio por microservicio + política de ciclo de vida para no acumular imágenes viejas).
  - **IAM OIDC Provider + Role para GitHub Actions** (CI/CD sin credenciales AWS estáticas guardadas en GitHub).
  - **NGINX Ingress Controller** (instalado vía Helm provider en Terraform, expone un Network/Application Load Balancer con URL pública estable).
- **Capa 2 (`infra/terraform/app/` o Helm en CI/CD):**
  - Despliega la aplicación (`Namespace`, `Secrets`, `ConfigMaps`, `PostgreSQL` multi-BD o RDS, `Deployments`, `Services`, `HPA`, `Ingress`) en ~2–3 minutos sobre el clúster listo.

### 3.6 Kubernetes (`k8s/helm/app-chart/`)
- Chart de **Helm** parametrizado (`values.yaml`) con:
  - 1 `Deployment` + `Service (ClusterIP)` + `HPA` por cada microservicio y el Frontend.
  - `StatefulSet` (con PVC GP3) para PostgreSQL con script de inicialización que crea 1 BD aislada por microservicio (`auth_db`, `svc2_db`, `svc3_db`, `svc4_db`).
  - `Ingress` único enrutando `/api/<servicio>/*` y `/` bajo la URL pública del Load Balancer (con opción HTTPS vía `sslip.io` + `cert-manager` si el LB resuelve IP/CNAME o HTTP/HTTPS según configuración).

### 3.7 CI/CD (`.github/workflows/ci-cd.yml`)
- **En Pull Request hacia `main` (CI):**
  - Job 1: Harness checks (OpenAPI contract validation, boundary guard, secret scan, linters).
  - Job 2 (Matriz paralela): Tests unitarios de cada microservicio + build del Frontend.
  - Job 3: `docker compose` integration + E2E smoke test de los 4 microservicios juntos.
  - Job 4: `terraform fmt -check`, `terraform validate` y `helm lint`.
- **Al hacer Merge / Dispatch de Despliegue (CD):**
  - Autentica con AWS vía OIDC (sin access keys fijas).
  - Construye y sube las imágenes etiquetadas con el SHA del commit a **Amazon ECR**.
  - Ejecuta `helm upgrade --install --wait --timeout 5m` en **Amazon EKS**.
  - Ejecuta verificación remota (`GET <URL>/api/<svc>/healthz` + flujo E2E) y publica la **URL verificada** en el Job Summary del workflow.

---

## 4. Estructura Objetivo en la Rama `feat/v2-microservices-eks`

```text
challenge/
├── AGENTS.md                         # Contrato maestro del orquestador v2 + Harness rules
├── PLAN_V2_MICROSERVICIOS_EKS.md     # Este plan arquitectónico
├── funcionalidades.md                # Única entrada funcional (nueva aplicación)
├── .agents/skills/                   # Skills de los agentes (SDD, Builders, Harness QA, Platform/EKS)
├── .github/workflows/
│   └── ci-cd.yml                     # Pipeline CI/CD completo (Harness + Matrix + ECR + EKS Helm + Smoke)
├── specs/
│   ├── 00-overview/                  # ARCHITECTURE.md, DOMAINS_AND_BOUNDARIES.md, SECURITY_AND_NFR.md
│   ├── 01-services/
│   │   ├── auth-service/             # SPEC.md, DATA_MODEL.md, openapi.yaml
│   │   ├── events-service/           # SPEC.md, DATA_MODEL.md, openapi.yaml
│   │   ├── tickets-service/          # SPEC.md, DATA_MODEL.md, openapi.yaml
│   │   ├── payments-analytics-service/ # SPEC.md, DATA_MODEL.md, openapi.yaml
│   │   └── frontend/                 # UI_SPEC.md, API_INTEGRATION.md
│   ├── 02-qa/                        # TEST_PLAN.md, ACCEPTANCE_TESTS.yaml
│   └── 03-tasks/                     # MASTER_BOARD.md + <modulo>.tasks.md con checks [ ] / [x]
├── harness/
│   ├── run_harness.py                # Punto único de ejecución del Harness (local y CI)
│   ├── check_openapi.py              # Valida código == contrato OpenAPI
│   ├── check_boundaries.py           # Impide acoplamiento entre microservicios
│   ├── check_tasks.py                # Verifica progreso y checklists en specs/03-tasks/
│   ├── check_secrets.py              # Escaneo de secretos antes de commit/CI
│   └── e2e_smoke.py                  # Pruebas de integración multi-servicio y smoke remoto
├── services/
│   ├── auth-service/                 # Microservicio 1 (Dockerfile, app/, tests/)
│   ├── events-service/               # Microservicio 2 (Dockerfile, app/, tests/)
│   ├── tickets-service/              # Microservicio 3 (Dockerfile, app/, tests/)
│   ├── payments-analytics-service/   # Microservicio 4 (Dockerfile, app/, tests/)
│   └── frontend/                     # SPA React + Vite + Tailwind + Nginx
├── docker-compose.yml                # Ecosistema completo local (4 servicios + PG + Gateway + UI)
├── k8s/helm/app-chart/               # Helm Chart declarativo para Kubernetes (EKS)
├── infra/
│   ├── terraform/platform/           # VPC + EKS + ECR + OIDC + NGINX Ingress Controller
│   ├── up.ps1                        # Levanta plataforma + despliega app + devuelve URL
│   └── destroy.ps1                   # Destruye EKS, LB, ECR y VPC para costo $0
├── qa/QA_REPORT.md                   # Evidencia auditable del Harness QA
└── deploy/DEPLOY_RESULT.md           # Evidencia auditable de despliegue en EKS + URL final
```

---

## 5. Plan de Ejecución en 6 Fases

| Fase | Objetivo | Tiempo estimado | Compuerta (Gate) |
| :--- | :--- | :---: | :--- |
| **Fase 0 — Diseño de Nuevo `funcionalidades.md` y Harness** | Definir los requerimientos de la nueva app, actualizar skills de agentes y crear el núcleo de `harness/` + Golden Template. | 10 min | `funcionalidades.md` listo + `harness/` operativo |
| **Fase 1 — Spec-Driven Development (`spec-architect`)** | Generar `DOMAINS.md`, `DATA_MODELS.md`, `contracts/*.openapi.yaml` y `ACCEPTANCE_TESTS.yaml`. | 10 min | **Gate 1:** 100% RFs mapeados y contratos OpenAPI válidos |
| **Fase 2 — Construcción Paralela (`service-builders` + `frontend`)** | Construir los 4 microservicios + Frontend + `docker-compose.yml` con Gateway Nginx local en paralelo. | 20 min | Builds locales y unit tests en verde |
| **Fase 3 — Validación Harness QA + Auto-Fix (`qa-harness`)** | Ejecutar `harness/run_harness.py` (contratos OpenAPI, boundaries, seguridad, `docker compose` E2E). Bucle auto-fix si falla algo. | 15 min | **Gate 2:** 100% PASS en `qa/QA_REPORT.md` |
| **Fase 4 — Terraform + Helm + CI/CD (`platform-infra`)** | Crear `infra/terraform/platform/`, `k8s/helm/app-chart/`, `.github/workflows/ci-cd.yml`, `up.ps1` y `destroy.ps1`. Abrir PR hacia `main` y validar CI en GitHub Actions. | 15 min | `terraform validate`, `helm lint` y CI de GitHub Actions en verde |
| **Fase 5 — Despliegue Real en AWS EKS, Verificación y Teardown** | Ejecutar `up.ps1` / CD hacia EKS real (`us-east-2`, `eks-admin`), verificar URL pública + todos los `/healthz` + flujo E2E + poblar datos demo, guardar evidencia en `deploy/DEPLOY_RESULT.md` y luego ejecutar `destroy.ps1` para dejar costo \$0 hasta la presentación. | 20–25 min | **Gate 3:** URL pública verificada en EKS + teardown verificado con 0 recursos activos |

---

## 6. Estrategia de Costos y Runbook para tu Presentación

- **Costo estimado mientras EKS está encendido:** ~\$0.10/h (Control Plane EKS) + ~\$0.08/h (2 nodos `t3.medium`) + ~\$0.025/h (Load Balancer) ≈ **~\$0.21 USD por hora**.
- **Ciclo seguro (costo total estimado < \$1 USD entre pruebas y presentación):**
  1. **Prueba real ahora:** Levantamos EKS (~15 min), probamos CI/CD + URL + datos demo, capturamos evidencias y ejecutamos `.\infra\destroy.ps1` → **costo regresa a \$0**.
  2. **Día de tu presentación (25–30 min antes de exponer):** Ejecutas `.\infra\up.ps1` (o disparas el workflow de GitHub Actions una vez arriba EKS), el sistema reconstruye todo idénticamente y te entrega la URL fresca lista para tu demo en vivo.
  3. **Al terminar la exposición:** Ejecutas `.\infra\destroy.ps1` y vuelves a **\$0**.

---

## 7. Propuestas de Nueva Aplicación para `funcionalidades.md`

Estas 3 opciones encajan **de forma 100% natural** en **4 microservicios + Frontend** (límites claros de negocio, reglas críticas para probar en Harness QA y demo visual muy atractiva):

### Opción A (Recomendada): **TicketWave — Plataforma de Eventos y Venta de Entradas con QR**
- **`auth-service`**: Usuarios, organizadores, validadores de puerta (RBAC), JWT, bloqueo por intentos fallidos, auditoría.
- **`events-service`**: Eventos, recintos, zonas con aforo limitado (VIP, General, Preferencial), precios dinámicos, catálogo público sin login.
- **`tickets-service`**: Órdenes de compra, reserva atómica de aforo (regla crítica anti-sobreventa), emisión de tickets PDF con código QR único, check-in/validación en puerta (regla anti-reingreso duplicado).
- **`payments-analytics-service`**: Pagos (Yape/Plin/tarjeta simulada), reembolsos con motivo obligatorio y liberación de aforo, dashboard de ingresos y ocupación por evento, exportación Excel/PDF.
- **Por qué brilla en la demo:** Puedes mostrar el catálogo público, comprar entradas, generar el ticket PDF con QR, escanear/validar un QR en modo móvil (primera vez entra, segunda vez lo rechaza) y ver cómo baja el aforo en vivo entre microservicios.

### Opción B: **SaludCloud — Gestión de Clínica, Citas Médicas, Recetas y Facturación**
- **`auth-service`**: Admin, Médicos, Recepcionistas, Pacientes (RBAC), sesiones con expiración por inactividad, auditoría.
- **`appointments-service`**: Médicos, especialidades, agenda de turnos, reserva/reprogramación/cancelación (regla anti-solapamiento de citas), portal público de disponibilidad.
- **`clinical-pharmacy-service`**: Atenciones médicas, recetas digitales, inventario de medicamentos con descuento automático de stock y alertas de stock mínimo.
- **`billing-reports-service`**: Boletas/comprobantes PDF, pagos parciales/totales, anulaciones auditadas, dashboard de ingresos y citas de 6 meses, exportación Excel/PDF.

### Opción C: **RapiEnvío Cloud — Plataforma de Logística y Envíos Urbanos (Courier)**
- **`auth-service`**: Admin, Despachadores, Repartidores, Clientes (RBAC), auditoría.
- **`shipments-service`**: Cotizador automático por zona/peso, creación de guías, máquina de estados (`creado → recolectado → en_ruta → entregado / incidencia`), tracking público por código sin login.
- **`fleet-routing-service`**: Repartidores, vehículos, asignación de rutas por zona, registro de hora y evidencia de entrega móvil.
- **`billing-reports-service`**: Liquidación de envíos, cobro contraentrega, facturas PDF, reportes Excel/PDF y dashboard operativo.

---

### Siguiente paso
1. Elige **Opción A (TicketWave)**, **Opción B (SaludCloud)**, **Opción C (RapiEnvío)** (o dime otra idea tuya).
2. Con tu elección, redactamos el nuevo `funcionalidades.md` y arrancamos **Fase 0 → Fase 5** en esta rama `feat/v2-microservices-eks` hasta dejar el **PR listo y la app desplegada y verificada en EKS**.
