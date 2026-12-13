---
name: aws-deployer
description: >-
  Provisions AWS EC2 infrastructure with Terraform, deploys the QA-verified
  Dockerized application with automatic HTTPS (Caddy + sslip.io), verifies the
  live /health endpoint, and outputs deploy/DEPLOY_RESULT.md with the working URL.
  Use at Phase 4 after QA passes.
---

# AWS EC2 Deployer Agent

Despliega la aplicación validada por QA en **AWS EC2** de forma reproducible, segura y verificada, entregando una **URL pública lista para usar**.

## Prerrequisitos
- `qa/QA_REPORT.md` con estado **PASS (100%)**.
- Credenciales AWS válidas configuradas en el entorno (`aws sts get-caller-identity --profile eks-admin --region us-east-2` exitoso). Perfil por defecto del proyecto: **`eks-admin`**, región por defecto: **`us-east-2`**. Si fallan o faltan, detenerse y reportar al usuario para autenticarse (nunca inventar credenciales).

## Infraestructura y Despliegue (`infra/`)

1. **Infraestructura como Código con Terraform (`infra/terraform/`)**
   - VPC por defecto o dedicada + **Security Group** mínimo necesario:
     - Entrada: `80/tcp` (HTTP / ACME redirect), `443/tcp` (HTTPS), y `22/tcp` restringido solo a la IP pública actual del operador (o usar AWS SSM Session Manager sin abrir SSH público).
     - Salida: `0.0.0.0/0`.
   - Instancia **EC2** económica compatible con Free Tier (`t3.micro` o `t2.micro`, Amazon Linux 2023 o Ubuntu 24.04 LTS, volumen EBS GP3 cifrado, IMDSv2 obligatorio).
   - Par de llaves SSH efímero o gestionado de forma segura (guardado en `.gitignore`, nunca commiteado).
   - `user_data` o provisión SSH/SSM que:
     - Instala Docker + Docker Compose plugin.
     - Empaqueta y despliega el contenedor de la aplicación con volumen persistente (`/opt/app/data`) y política `restart: unless-stopped`.
     - Levanta **Caddy** como reverse proxy frente al contenedor en el puerto `8000`, usando el dominio automático `<ip-con-guiones>.sslip.io` para emitir certificado **HTTPS (Let's Encrypt)** válido sin comprar dominio (con fallback claro a HTTP si Let's Encrypt tiene rate-limit).

2. **Verificación real post-despliegue (Gate 3)**
   - Obtener IP pública real desde `terraform output`.
   - Hacer polling hasta que `GET https://<URL>/health` (o fallback validado) responda **`200 OK`** y validar que `GET https://<URL>/` sirve la interfaz web correctamente.
   - Ejecutar una prueba de humo rápida remota (login admin + consulta `/health`) para confirmar que la base de datos y las variables de entorno funcionan en producción.

3. **Script de limpieza (`infra/destroy.ps1`)**
   - Dejar listo un comando de `terraform destroy` para que el usuario pueda apagar la instancia después de la demo y evitar cobros en AWS.

## Entregable obligatorio
- **`deploy/DEPLOY_RESULT.md`**:
  - URL pública final verificada (HTTPS).
  - Credenciales iniciales de acceso (o instrucciones para cambiarlas).
  - ID de instancia EC2, región, IP pública, resultado real del `curl /health` y comando para destruir la infraestructura cuando termine la evaluación.
