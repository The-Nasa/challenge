# Tablero Maestro de Tareas — TicketWave v2 (Task Harness)

**Rama:** `feat/v2-microservices-eks`  
**Leyenda:** `[ ]` Pendiente · `[/]` En progreso · `[x]` Completado con evidencia verificada

---

## Fase 0 — Preparación, `funcionalidades.md` y Harness Base
- [x] Definir `funcionalidades.md` de TicketWave (31 RFs, 6 RNFs, 7 Reglas de Negocio Clave)
- [x] Actualizar skills multi-agente v2 (`.agents/skills/*`) y contrato maestro `AGENTS.md`
- [x] Implementar scripts deterministas del Harness (`harness/run_harness.py`, `check_openapi.py`, `check_boundaries.py`, `check_tasks.py`, `check_secrets.py`)
- [x] Crear Golden Template en `services/_template/`

## Fase 1 — Spec-Driven Development (`spec-architect` — Gate 1)
- [x] Crear documentación transversal (`specs/00-overview/{ARCHITECTURE,DOMAINS_AND_BOUNDARIES,SECURITY_AND_NFR}.md`)
- [x] Crear especificaciones, modelos de datos y contratos OpenAPI 3.1 por microservicio (`specs/01-services/{auth-service,events-service,tickets-service,payments-analytics-service,frontend}/`)
- [x] Crear plan de pruebas y escenarios ejecutables (`specs/02-qa/{TEST_PLAN.md,ACCEPTANCE_TESTS.yaml}`)
- [x] Crear tableros granulares de tareas (`specs/03-tasks/*.tasks.md`)
- [x] Aprobar Gate 1: `python harness/run_harness.py --mode specs` finaliza con código `0` (`OVERALL: PASS`)

## Fase 2 — Construcción Paralela de Microservicios y Frontend
- [x] Completar `services/auth-service/` (ver `specs/03-tasks/auth-service.tasks.md`)
- [x] Completar `services/events-service/` (ver `specs/03-tasks/events-service.tasks.md`)
- [x] Completar `services/tickets-service/` (ver `specs/03-tasks/tickets-service.tasks.md`)
- [x] Completar `services/payments-analytics-service/` (ver `specs/03-tasks/payments-analytics.tasks.md`)
- [x] Completar `services/frontend/` (ver `specs/03-tasks/frontend.tasks.md`)
- [x] Crear `docker-compose.yml` con PostgreSQL multi-BD (`auth_db`, `events_db`, `tickets_db`, `payments_db`) y Gateway Nginx unificado

## Fase 3 — Harness Engineering QA y Bucle Auto-Fix (`qa-harness` — Gate 2)
- [x] Completar `harness/e2e_smoke.py` cubriendo las 7 Reglas de Negocio Clave (ver `specs/03-tasks/qa-harness.tasks.md`)
- [x] Aprobar Gate 2: `python harness/run_harness.py --mode full` con código `0` (100% PASS) y publicar `qa/QA_REPORT.md`

## Fase 4 — Plataforma Terraform, Helm Chart y CI/CD (`platform-eks-deployer`)
- [x] Crear IaC Terraform Capa 1 (`infra/terraform/platform/`), Helm Chart (`k8s/helm/app-chart/`), `.github/workflows/ci-cd.yml`, `infra/up.ps1` y `infra/destroy.ps1` (ver `specs/03-tasks/infra-cicd.tasks.md`)
- [x] Validar `terraform fmt -check`, `terraform validate`, `helm lint` y checks de CI en PR hacia `main`

## Fase 5 — Despliegue Real en Amazon EKS, Verificación Remota y Teardown (Gate 3)
- [ ] Ejecutar despliegue real en Amazon EKS (`us-east-2`, perfil `eks-admin`), poblar datos demo y aprobar Gate 3 (`GET <URL>/api/<svc>/healthz` + `/readyz` + E2E remoto)
- [ ] Registrar evidencia y URL verificada en `deploy/DEPLOY_RESULT.md` y ejecutar `infra/destroy.ps1` para dejar costo `$0`
