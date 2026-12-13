# Resultado de Despliegue en AWS EC2 (Deploy Result — Gate 3)

- **Proyecto:** Sistema de Gestión de Pensión de Comidas
- **Fase:** Fase 4 — Aprovisionamiento Terraform & Despliegue en AWS EC2 (Gate 3)
- **Fecha de verificación:** 13/12/2026 (hora `America/Lima`)
- **Estado Gate 3:** **APROBADO (100% VERIFICADO EN VIVO CON HTTPS VÁLIDO)**

---

## 1. URLs Públicas Verificadas

| Recurso | URL Pública (HTTPS) | Acceso |
|---|---|---|
| **Aplicación Web (Panel Administrativo)** | **https://3-129-62-85.sslip.io** | Requiere inicio de sesión |
| **Menú del Día Público (sin autenticación)** | **https://3-129-62-85.sslip.io/menu-hoy** | Público (compartible por WhatsApp) |
| **Endpoint de Salud (`/health`)** | **https://3-129-62-85.sslip.io/health** | Público (`200 OK` JSON) |
| **API Pública de Menú del Día** | **https://3-129-62-85.sslip.io/api/v1/public/menu/today** | Público (`200 OK` JSON) |

- **Certificado TLS:** Emitido automáticamente por **Caddy (`caddy:2-alpine`)** vía **Let's Encrypt** (`acme-v02.api.letsencrypt.org-directory`) para `3-129-62-85.sslip.io` (`TLS_VERIFY=0`).

---

## 2. Credenciales Iniciales de Acceso (Demo)

> **Importante de seguridad:** Estas credenciales corresponden únicamente al usuario administrador sembrado para la evaluación/demo. **Cámbialas inmediatamente en el primer inicio de sesión** desde el módulo de usuarios/recuperación. El secreto `JWT_SECRET_KEY` (64 caracteres hexadecimales aleatorios) fue generado directamente dentro de la instancia EC2 en `/opt/pension-app/.env` (`chmod 600`) y **no existe en este repositorio**.

- **Correo:** `admin@pension.local`
- **Contraseña inicial:** definida en `/opt/pension-app/.env` en la instancia EC2 (entregada en privado al operador; nunca commiteada al repositorio)
- **Rol:** `admin`

---

## 3. Recursos Aprovisionados en AWS (`infra/terraform/`)

| Parámetro | Valor |
|---|---|
| **Cuenta AWS / Perfil** | Perfil `eks-admin` (Cuenta `881893826841`) |
| **Región AWS** | `us-east-2` (US East — Ohio) |
| **ID de Instancia EC2** | `i-06c8a98df993e182e` |
| **Tipo de Instancia** | `t3.micro` (Free-Tier friendly, `cpu_credits = "standard"`) |
| **AMI** | `ami-064e9f551eeaee19a` (Ubuntu Server 24.04 LTS Noble, Canonical `099720109477`) |
| **IP Pública** | `3.129.62.85` |
| **DNS Público EC2** | `ec2-3-129-62-85.us-east-2.compute.amazonaws.com` |
| **Dominio HTTPS (`sslip.io`)** | `3-129-62-85.sslip.io` |
| **VPC / Subnet** | VPC por defecto (`vpc-0e33fb1e2d2b4a74b`), Subnet pública (`subnet-00501a8f68953a3a9`) |
| **Security Group** | `sg-00f7263d069acfd84` (`80/tcp` `0.0.0.0/0`, `443/tcp` `0.0.0.0/0`, `22/tcp` restringido solo a IP `/32` del operador) |
| **Almacenamiento EBS** | `20 GiB` `gp3`, cifrado en reposo (`encrypted = true`), `delete_on_termination = true` |
| **Endurecimiento EC2** | IMDSv2 obligatorio (`http_tokens = "required"`, `http_put_response_hop_limit = 2`), swap `2 GiB`, llave SSH ED25519 efímera excluida por `.gitignore` |
| **Contenedores en Producción** | `pension-app` (FastAPI + SPA React/Vite, volumen persistente `/opt/pension-app/data:/data`, `healthy`) + `pension-caddy` (Caddy 2 reverse proxy + TLS automático) |

---

## 4. Evidencia Real de Verificación Remota (Gate 3)

Todas las validaciones se ejecutaron desde la máquina local contra **`https://3-129-62-85.sslip.io`** con **verificación estricta de certificado TLS (`verify=True`)**.

### 4.1 Suite de Verificación HTTPS en Vivo (`httpx` TLS estricto)

```text
=== Gate 3 Live Verification against https://3-129-62-85.sslip.io (strict TLS verify=True) ===
[1/5] OK GET /health -> HTTP 200 (782.9 ms) on attempt 1
      Body: {"status":"ok","database":"connected","timezone":"America/Lima","server_time":"13/12/2026 11:57:00","version":"1.0.0"}
[2/5] OK GET / -> HTTP 200 (201.3 ms, 821 bytes, contains <div id="root">)
[3/5] OK GET /menu-hoy -> HTTP 200 (204.8 ms)
      OK GET /api/v1/public/menu/today -> HTTP 200 (203.8 ms) Body: {"business_name":"Mi Pensión de Comidas","business_phone":"","logo_url":null,"menu_date":"2026-12-13","menu_date_formatted":"13/12/2026","menu":null,"whatsapp_share_url":null}
[4/5] OK POST /api/v1/auth/login -> HTTP 200 (511.2 ms), user=admin@pension.local, role=admin, token_len=221
[5/5] OK GET /api/v1/dashboard -> HTTP 200 (207.7 ms) Body: {"monthly_income":0.0,"active_clients_count":0,"expiring_subscriptions_count":0,"morosos_count":0,"today_deliveries":{"total":0,"pendiente":0,"entregada":0,"no_entregada":0,"reprogramada":0},"income_last_6_months":[{"month":"2026-07","label
=== GATE 3 LIVE VERIFICATION: 100% PASSED ===
```

### 4.2 Verificación `curl.exe` con TLS Estricto

```powershell
curl.exe -fsS -w "`nHTTP_CODE=%{http_code} TIME_TOTAL=%{time_total}s TLS_VERIFY=%{ssl_verify_result}`n" "https://3-129-62-85.sslip.io/health"
```

```text
{"status":"ok","database":"connected","timezone":"America/Lima","server_time":"13/12/2026 11:57:04","version":"1.0.0"}
HTTP_CODE=200 TIME_TOTAL=1.605795s TLS_VERIFY=0
```

### 4.3 Estado de Contenedores y Emisión Let's Encrypt en EC2

```text
NAME            IMAGE             COMMAND                  SERVICE   CREATED              STATUS                        PORTS
pension-app     pension-app-app   "uvicorn app.main:ap…"   app       About a minute ago   Up About a minute (healthy)   8000/tcp
pension-caddy   caddy:2-alpine    "caddy run --config …"   caddy     About a minute ago   Up About a minute             0.0.0.0:80->80/tcp, [::]:80->80/tcp, 0.0.0.0:443->443/tcp, [::]:443->443/tcp, 443/udp, 2019/tcp
{"level":"info","ts":1797180981.8401604,"logger":"tls.obtain","msg":"certificate obtained successfully","identifier":"3-129-62-85.sslip.io","issuer":"acme-v02.api.letsencrypt.org-directory"}
```

---

## 5. Limpieza / Destrucción de Infraestructura (Evitar Cobros en AWS)

Cuando finalice la evaluación o demo, ejecuta desde la raíz del repositorio en PowerShell:

```powershell
.\infra\destroy.ps1
```

Para destruir sin confirmación interactiva:

```powershell
.\infra\destroy.ps1 -AutoApprove
```

El script utiliza automáticamente el perfil `AWS_PROFILE=eks-admin` en la región `us-east-2` y ejecuta `terraform destroy` sobre `infra/terraform/` eliminando la instancia EC2, el Security Group y el Key Pair de AWS.
