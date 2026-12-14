# Tareas — QA Harness y Verificación Multi-Servicio (`harness/` & `qa/`)

**Contrato:** `specs/02-qa/{TEST_PLAN.md, ACCEPTANCE_TESTS.yaml}`

- [x] Implementar `harness/e2e_smoke.py` ejecutable contra Gateway local (`http://localhost:8080`) y contra URL remota de Amazon EKS (`--base-url`)
- [x] Validar en `e2e_smoke.py` las sondas `/api/<svc>/healthz` y `/api/<svc>/readyz` de los 4 microservicios + Frontend `/` + bloqueo `403` de rutas `/internal/*` desde el Gateway
- [x] Validar en `e2e_smoke.py` todas las **7 Reglas de Negocio Clave** (`BR-01` cero sobreventa y `agotado`, `BR-02` QR un solo uso, `BR-03` rechazo de ticket reembolsado/inválido, `BR-04` cancelación/expiración libera aforo, `BR-05` integridad financiera de reembolsos + dashboard 6 meses + Excel/PDF + auditoría, `BR-06` inmutabilidad de precio + bloqueo borrado de evento con ventas, `BR-07` RBAC + bloqueo `423` + revocación en logout)
- [x] Ejecutar `python harness/run_harness.py --mode full --json-out qa/harness_result.json` sobre `docker compose up -d --build`
- [x] Coordinar bucle de auto-reparación (máx. 5 ciclos) hasta lograr 100% PASS en contratos OpenAPI, boundaries, secretos, checklists, unit tests y E2E multi-servicio
- [x] Generar reporte auditable `qa/QA_REPORT.md` con evidencia real de comandos, tiempos de respuesta (< 2s) y resultados de Gate 2
