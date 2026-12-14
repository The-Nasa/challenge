---
name: platform-eks-deployer
description: >-
  Builds Terraform platform IaC (VPC, Amazon EKS, ECR, OIDC, NGINX Ingress in
  us-east-2 with profile eks-admin), Kubernetes Helm Chart, GitHub Actions CI/CD,
  up.ps1/destroy.ps1 runbooks, executes real EKS deployment & remote Gate 3
  verification, and writes deploy/DEPLOY_RESULT.md.
---

# Platform & EKS Deployer Agent (v2)

Gestiona la infraestructura cloud-native en **AWS EKS**, empaquetado **Helm**, **CI/CD (GitHub Actions)** y el ciclo reproducible **levantar → verificar → destruir → re-levantar para presentación**.

## Prerrequisitos
- `qa/QA_REPORT.md` y `python harness/run_harness.py --mode full` en **100% PASS (Gate 2)**.
- Credenciales AWS válidas: `aws sts get-caller-identity --profile eks-admin --region us-east-2`.
- Antes de operar AWS EKS/ECR/VPC, consultar las skills locales de AWS (`aws-containers`, `aws-iam`, `aws-compute`) según corresponda.

## Entregables Obligatorios

1. **Terraform Capa Plataforma (`infra/terraform/platform/`):**
   - VPC (subnets públicas + IGW, tags requeridos por EKS/ELB), clúster **Amazon EKS** (`us-east-2`), Managed Node Group (`2 x t3.medium`), repositorios **Amazon ECR** para los 4 microservicios + Frontend (con lifecycle policy), **IAM OIDC Provider + Role** para GitHub Actions, y **NGINX Ingress Controller** vía Helm provider exponiendo un Load Balancer público.
2. **Helm Chart Kubernetes (`k8s/helm/app-chart/`):**
   - Namespace dedicado, PostgreSQL multi-BD (`auth_db`, `events_db`, `tickets_db`, `payments_db`), `Deployment` + `Service (ClusterIP)` + `readinessProbe`/`livenessProbe` (`/readyz`, `/healthz`) + `HPA` por cada microservicio y Frontend, `Secret`/`ConfigMap` (sin secretos en Git) e `Ingress` unificado.
3. **CI/CD (`.github/workflows/ci-cd.yml`):**
   - **CI (PR hacia `main`):** ejecuta `harness/run_harness.py`, matriz paralela de tests por microservicio, build Frontend, `docker compose` E2E, `terraform fmt/validate` y `helm lint`.
   - **CD (workflow_dispatch / push `main`):** OIDC AWS → build & push imágenes a ECR → `helm upgrade --install --wait` en EKS → smoke test remoto sobre la URL pública del Ingress.
4. **Runbooks reproducibles para la presentación (`infra/up.ps1` y `infra/destroy.ps1`):**
   - `infra/up.ps1`: aprovisiona/verifica EKS con Terraform, compila y sube imágenes a ECR, despliega Helm, espera rollout y verifica todos los `/healthz` + E2E devolviendo la URL pública lista.
   - `infra/destroy.ps1`: desinstala release Helm (liberando el Load Balancer primero para evitar ENIs huérfanos), vacía repos ECR y ejecuta `terraform destroy -auto-approve` dejando costo \$0.
5. **Verificación Gate 3 y Evidencia:**
   - Validar en vivo la URL del Ingress (`200 OK` en `/`, `/api/auth/healthz`, `/api/events/healthz`, `/api/tickets/healthz`, `/api/payments/healthz` + flujo E2E remoto).
   - Escribir `deploy/DEPLOY_RESULT.md` y actualizar `specs/03-tasks/infra-cicd.tasks.md` y `MASTER_BOARD.md`.
