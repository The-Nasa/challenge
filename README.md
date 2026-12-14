# TicketWave v2 — Spec-to-URL Cloud-Native Software Factory (Microservicios + Harness + Terraform + EKS + CI/CD)

Fábrica autónoma multi-agente v2 que recibe únicamente [`funcionalidades.md`](funcionalidades.md) y ejecuta de punta a punta **Spec-Driven Development (SDD) → Construcción Paralela de 4 Microservicios + Frontend → Harness Engineering QA → CI/CD (GitHub Actions + OIDC + ECR) → Kubernetes (Amazon EKS con Terraform + Helm)**, entregando una **URL pública verificada**.

---

## Arquitectura Cloud-Native (8 Pilares)

```text
funcionalidades.md (31 RFs · 6 RNFs · 7 Reglas de Negocio Clave)
       │
       ▼
[1. Spec-Driven Development]   specs/00-overview/, 01-services/<svc>/openapi.yaml, 02-qa/, 03-tasks/
       │  (Gate 1: harness/run_harness.py --mode specs)
       ▼
[2. Parallel Microservices]    auth-service · events-service · tickets-service · payments-analytics-service · frontend
       │  (SOLID · Clean Code · Database-per-Service · Gestalt/Nielsen UI)
       ▼
[3. Harness Engineering QA]    harness/run_harness.py --mode full (OpenAPI + Boundaries + Secrets + 97 Pytest + 10 E2E)
       │  (Gate 2: qa/QA_REPORT.md 100% PASS)
       ▼
[4. CI/CD + Terraform + EKS]   GitHub Actions (OIDC) → Amazon ECR → Amazon EKS (Helm + NGINX Ingress + HPA)
       │  (Gate 3: /api/<svc>/healthz + /readyz + E2E remoto)
       ▼
  [URL Pública Única Verificada]
```

## Estructura del Repositorio (`feat/v2-microservices-eks`)

```text
.
├── AGENTS.md                         # Contrato del orquestador v2 y reglas inquebrantables de Harness
├── PLAN_V2_MICROSERVICIOS_EKS.md     # Plan maestro arquitectónico v2
├── funcionalidades.md                # Única entrada funcional (TicketWave)
├── .agents/skills/                   # Playbooks de agentes (SDD, Service Builder, UI/UX Craft, QA Harness, EKS)
├── .github/workflows/ci-cd.yml       # Pipeline CI (PR) + CD (OIDC → ECR → Helm en EKS → Gate 3)
├── specs/
│   ├── 00-overview/                  # ARCHITECTURE, DOMAINS_AND_BOUNDARIES, SECURITY_AND_NFR
│   ├── 01-services/                  # SPEC.md, DATA_MODEL.md y openapi.yaml por servicio + frontend
│   ├── 02-qa/                        # TEST_PLAN.md y ACCEPTANCE_TESTS.yaml
│   └── 03-tasks/                     # MASTER_BOARD.md y checklists granulares (*.tasks.md)
├── harness/                          # Harness determinista (run_harness, check_openapi, check_boundaries, check_tasks, check_secrets, e2e_smoke)
├── services/
│   ├── _template/                    # Golden Template no-root con /healthz, /readyz y logs JSON
│   ├── auth-service/                 # Identidad, RBAC (4 roles), lockout 423, sesiones 30m, auditoría
│   ├── events-service/               # Catálogo público, zonas, aforo atómico anti-sobreventa, estado agotado
│   ├── tickets-service/              # Reservas 15m, QR único, PDF tickets, check-in móvil y aforo en vivo
│   ├── payments-analytics-service/   # Pagos, comprobantes, boletas PDF, cupones, reembolsos, dashboard y Excel/PDF
│   └── frontend/                     # SPA React 18 + Vite + Tailwind + Nginx (Gestalt + Nielsen)
├── gateway/                          # Nginx local + init-multi-db.sql (4 BDs aisladas en PostgreSQL 16)
├── docker-compose.yml                # Ecosistema multi-servicio local completo (puerto 8080)
├── k8s/helm/app-chart/               # Helm Chart declarativo (StatefulSet PG, 5 Deployments, HPAs, Ingress)
├── infra/
│   ├── terraform/platform/           # Capa 1 AWS: VPC, Amazon EKS 1.31, EBS CSI, 5 ECR, OIDC GitHub, NGINX Ingress
│   ├── up.ps1                        # Levanta EKS + ECR + Helm + Gate 3 + datos demo en 1 comando
│   ├── destroy.ps1                   # Destruye Helm + LB + EKS + ECR + VPC dejando costo $0
│   └── seed_demo.py                  # Poblador idempotente de eventos, órdenes, tickets y check-ins demo
├── qa/QA_REPORT.md                   # Evidencia Gate 2 (97 unit tests + 10 E2E multi-servicio)
└── deploy/DEPLOY_RESULT.md           # Evidencia Gate 3 en Amazon EKS y URL pública verificada
```

---

## Ejecución Local Rápida (7 Contenedores)

```powershell
docker compose up -d --build
# Aplicación + Gateway unificado en http://localhost:8080
.venv\Scripts\python.exe harness\run_harness.py --mode full
docker compose down -v
```

## Runbook de Despliegue y Limpieza en Amazon EKS (`us-east-2`, perfil `eks-admin`)

**Levantar antes de la presentación (~15–20 min):**
```powershell
.\infra\up.ps1 -SeedDemo
```

**Destruir al terminar para volver a costo `$0`:**
```powershell
.\infra\destroy.ps1 -AutoApprove
```
