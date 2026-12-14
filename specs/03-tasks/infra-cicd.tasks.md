# Tareas — Plataforma Terraform, Helm Chart, CI/CD y Despliegue EKS (`infra/`, `k8s/`, `.github/`)

**Región AWS:** `us-east-2` · **Perfil AWS:** `eks-admin`

- [x] Crear Terraform Capa 1 en `infra/terraform/platform/` (VPC, subnets, IGW, Security Groups, Amazon EKS + Managed Node Group `2 x t3.medium`, 5 repositorios Amazon ECR con lifecycle policy, GitHub Actions OIDC Provider + IAM Role y NGINX Ingress Controller)
- [x] Crear Helm Chart declarativo en `k8s/helm/app-chart/` (Namespace, Secrets, ConfigMaps, StatefulSet PostgreSQL multi-BD con init script y PVC, 5 Deployments con probes `/healthz` y `/readyz`, Services ClusterIP, HPAs e Ingress unificado sin path-rewrites bloqueando `/internal/*`)
- [x] Crear pipeline completo `.github/workflows/ci-cd.yml` (PR CI: Harness + matriz unit tests + frontend build + docker-compose E2E + `terraform validate` + `helm lint`; CD: OIDC AWS + ECR push + `helm upgrade --install --wait` + smoke remoto Gate 3)
- [x] Crear runbooks idempotentes `infra/up.ps1` (provisiona EKS, construye y sube imágenes a ECR, despliega Helm, pobla datos demo y devuelve URL pública verificada) e `infra/destroy.ps1` (elimina release Helm, LB, EKS, ECR y VPC dejando costo `$0`)
- [x] Validar localmente `terraform fmt -check`, `terraform validate` y `helm lint` sin errores
- [ ] Ejecutar despliegue real en Amazon EKS (`us-east-2`, `eks-admin`), aprobar Gate 3 (`kubectl rollout status` + `/api/<svc>/healthz` & `/readyz` `200 OK` + `harness/e2e_smoke.py --base-url <URL>`), poblar datos demo y documentar evidencia en `deploy/DEPLOY_RESULT.md`
- [ ] Ejecutar `infra/destroy.ps1` tras capturar evidencia y confirmar 0 recursos EKS/LB activos (costo `$0` hasta la presentación)
