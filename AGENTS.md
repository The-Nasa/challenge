# Spec-to-URL Cloud-Native Software Factory (v2 — Microservicios + Harness + EKS + CI/CD)

Este repositorio implementa una **fábrica autónoma multi-agente v2**: recibe únicamente un archivo de requerimientos funcionales (`funcionalidades.md`) y ejecuta de punta a punta **Spec-Driven Development (SDD) → Construcción Paralela de Microservicios → Harness Engineering QA (auto-reparación) → CI/CD (GitHub Actions + ECR) → Kubernetes (Amazon EKS con Terraform + Helm)**, entregando una **URL pública verificada**.

## Equipo de Agentes v2

1. **`spec-architect`** (`.agents/skills/spec-architect/SKILL.md`)
   Descompone `funcionalidades.md` en especificaciones modulares por carpeta (`specs/00-overview/`, `specs/01-services/<svc>/`, `specs/02-qa/`), contratos ejecutables **OpenAPI 3.1** y tableros de tareas con checklists (`specs/03-tasks/*.tasks.md`).
2. **`service-builder`** (`.agents/skills/service-builder/SKILL.md`)
   Se ejecuta en paralelo (1 instancia por microservicio) para construir cada microservicio en `services/<svc>/` siguiendo `services/_template/`, su contrato `openapi.yaml` y su base de datos aislada (*Database-per-Service*).
3. **`frontend-builder`** (`.agents/skills/frontend-builder/SKILL.md`)
   Construye la SPA mobile-first en `services/frontend/` (React + Vite + Tailwind + Nginx) consumiendo las rutas unificadas del API Gateway / Ingress.
4. **`qa-harness`** (`.agents/skills/qa-harness/SKILL.md`)
   Ejecuta el **Harness determinista** (`python harness/run_harness.py`) — validación de contratos OpenAPI, aislamiento entre servicios, escaneo de secretos, auditoría de checklists, pruebas unitarias y `docker compose` E2E — coordinando el bucle de auto-reparación hasta pasar al 100% (`qa/QA_REPORT.md`).
5. **`platform-eks-deployer`** (`.agents/skills/platform-eks-deployer/SKILL.md`)
   Construye la infraestructura en 2 capas con **Terraform** (`infra/terraform/platform/` — VPC, EKS, ECR, OIDC, NGINX Ingress en `us-east-2` con perfil `eks-admin`), **Helm Chart** (`k8s/helm/app-chart/`), **GitHub Actions CI/CD** (`.github/workflows/ci-cd.yml`), `infra/up.ps1`, `infra/destroy.ps1` y verifica el despliegue real (`deploy/DEPLOY_RESULT.md`).

## Reglas Inquebrantables de Harness Engineering y SDD

- **Spec-Driven First (Gate 1):** Ningún agente escribe código sin especificaciones modulares en `specs/00-overview/`, `specs/01-services/<svc>/{SPEC.md,DATA_MODEL.md,openapi.yaml}`, `specs/02-qa/` y `specs/03-tasks/*.tasks.md` validadas por `harness/run_harness.py --mode specs`.
- **Aislamiento estricto de microservicios:** Prohibido importar código de otro microservicio o conectarse a la base de datos de otro microservicio. Toda comunicación inter-servicio es vía HTTP/REST documentada en OpenAPI.
- **Estado externalizado en Markdown (Task Harness):** Cada agente actualiza su archivo `specs/03-tasks/<modulo>.tasks.md` (`[ ]` → `[/]` → `[x]`) y `specs/03-tasks/MASTER_BOARD.md`. **Prohibido marcar `[x]` sin evidencia real de prueba/comando exitoso.**
- **Cero alucinaciones de éxito (Gate 2 y Gate 3):**
  - Gate 2: `python harness/run_harness.py --mode full` debe finalizar con código `0` (100% PASS en contratos, boundaries, secretos, checklists, unit tests y `docker compose` E2E; máximo 5 ciclos de auto-reparación).
  - Gate 3: Rollout de Helm en verde (`kubectl rollout status`) + `GET <URL>/api/<svc>/healthz` y `/readyz` retornando `200 OK` + flujo E2E remoto aprobado antes de entregar la URL final.
- **Seguridad y Git:** Prohibido hardcodear credenciales AWS, secretos JWT o contraseñas reales en el repo. Desarrollo siempre en rama dedicada (`feat/v2-microservices-eks`) con Pull Request hacia `main`.
