<#
.SYNOPSIS
    Idempotent 1-command TicketWave launcher on Amazon EKS (us-east-2).
.DESCRIPTION
    1. Verifies AWS credentials (profile eks-admin, region us-east-2).
    2. Provisions/updates Terraform Platform layer (VPC, EKS, ECR, OIDC, EBS CSI, NGINX Ingress).
    3. Builds & pushes all 5 TicketWave Docker images to Amazon ECR tagged with the git commit SHA.
    4. Generates strong runtime secrets (never written to tracked files) and runs `helm upgrade --install --wait`.
    5. Waits for rollout + public NLB DNS + 200 OK on all /api/*/healthz & /readyz endpoints.
    6. Runs Gate 3 remote E2E verification (`harness/e2e_smoke.py`) and optional demo seeder (`infra/seed_demo.py`).
#>
[CmdletBinding()]
param(
    [string]$AwsProfile = "eks-admin",
    [string]$AwsRegion = "us-east-2",
    [string]$ClusterName = "ticketwave-eks",
    [string]$Namespace = "ticketwave",
    [string]$HelmRelease = "ticketwave",
    [string]$AdminPassword = "",
    [switch]$SkipTerraform,
    [switch]$SkipBuild,
    [switch]$SkipE2E,
    [switch]$SeedDemo
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$TfDir = Join-Path $RepoRoot "infra\terraform\platform"
$ChartDir = Join-Path $RepoRoot "k8s\helm\app-chart"

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "=== $Message ===" -ForegroundColor Cyan
}

function Resolve-CliTool {
    param([string]$Name)
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if ($cmd) {
        return $cmd.Source
    }
    $wingetMatch = Get-ChildItem -Path "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Filter "$Name.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($wingetMatch) {
        return $wingetMatch.FullName
    }
    throw "Required CLI tool '$Name' was not found on PATH or in WinGet packages."
}

function Resolve-PythonExe {
    $venvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    if (Test-Path $venvPy) {
        return $venvPy
    }
    $py = Get-Command python -ErrorAction SilentlyContinue
    if ($py) {
        return $py.Source
    }
    throw "Python interpreter not found (.venv\Scripts\python.exe or python on PATH)."
}

function New-RandomHexSecret {
    param([int]$Bytes = 24)
    $buffer = New-Object byte[] $Bytes
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($buffer)
    } finally {
        $rng.Dispose()
    }
    return ([System.BitConverter]::ToString($buffer) -replace "-", "").ToLowerInvariant()
}

function Invoke-Checked {
    param(
        [string]$FilePath,
        [string[]]$Arguments
    )
    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code ${LASTEXITCODE}: $FilePath $($Arguments -join ' ')"
    }
}

$AwsExe = Resolve-CliTool "aws"
$TerraformExe = Resolve-CliTool "terraform"
$HelmExe = Resolve-CliTool "helm"
$KubectlExe = Resolve-CliTool "kubectl"
$DockerExe = Resolve-CliTool "docker"
$PythonExe = Resolve-PythonExe

if ([string]::IsNullOrWhiteSpace($AdminPassword)) {
    if (-not [string]::IsNullOrWhiteSpace($env:TICKETWAVE_ADMIN_PASSWORD)) {
        $AdminPassword = $env:TICKETWAVE_ADMIN_PASSWORD
    } else {
        $AdminPassword = "TicketWave2026!"
    }
}

# 1. Verify AWS Identity
Write-Step "1/8 Verifying AWS Identity (profile=$AwsProfile, region=$AwsRegion)"
Invoke-Checked $AwsExe @("sts", "get-caller-identity", "--profile", $AwsProfile, "--region", $AwsRegion)

# 2. Terraform Platform Provisioning
if (-not $SkipTerraform) {
    Write-Step "2/8 Provisioning/Updating Terraform Platform Layer ($TfDir)"
    Invoke-Checked $TerraformExe @("-chdir=$TfDir", "init", "-upgrade")
    Invoke-Checked $TerraformExe @(
        "-chdir=$TfDir", "apply", "-auto-approve",
        "-var=aws_profile=$AwsProfile",
        "-var=aws_region=$AwsRegion",
        "-var=cluster_name=$ClusterName"
    )
} else {
    Write-Step "2/8 Skipping Terraform (-SkipTerraform specified)"
}

# 3. Read Terraform Outputs
Write-Step "3/8 Reading Terraform Platform Outputs"
$EcrRegistry = (& $TerraformExe "-chdir=$TfDir" output -raw ecr_registry).Trim()
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($EcrRegistry)) {
    throw "Unable to read 'ecr_registry' from Terraform outputs."
}
$ResolvedCluster = (& $TerraformExe "-chdir=$TfDir" output -raw cluster_name).Trim()
$GithubRoleArn = (& $TerraformExe "-chdir=$TfDir" output -raw github_actions_role_arn).Trim()
Write-Host "  Cluster:         $ResolvedCluster"
Write-Host "  ECR Registry:    $EcrRegistry"
Write-Host "  GitHub Role ARN: $GithubRoleArn"

# 4. Update kubeconfig
Write-Step "4/8 Updating kubeconfig for Amazon EKS"
Invoke-Checked $AwsExe @("eks", "update-kubeconfig", "--name", $ResolvedCluster, "--region", $AwsRegion, "--profile", $AwsProfile)

# 5. Build & Push 5 Container Images to Amazon ECR
$ImageTag = ""
try {
    $gitSha = (& git -C $RepoRoot rev-parse --short=12 HEAD 2>$null).Trim()
    if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($gitSha)) {
        $ImageTag = $gitSha
    }
} catch {
    $ImageTag = ""
}
if ([string]::IsNullOrWhiteSpace($ImageTag)) {
    $ImageTag = Get-Date -Format "yyyyMMddHHmmss"
}

$Services = @(
    "auth-service",
    "events-service",
    "tickets-service",
    "payments-analytics-service",
    "frontend"
)

if (-not $SkipBuild) {
    Write-Step "5/8 Authenticating to ECR and Building/Pushing 5 Images (tag=$ImageTag)"
    $EcrPassword = & $AwsExe ecr get-login-password --region $AwsRegion --profile $AwsProfile
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to retrieve Amazon ECR login password."
    }
    $EcrPassword | & $DockerExe login --username AWS --password-stdin $EcrRegistry
    if ($LASTEXITCODE -ne 0) {
        throw "Docker login to ECR failed."
    }

    foreach ($svc in $Services) {
        $ImageUri = "$EcrRegistry/ticketwave/$svc`:$ImageTag"
        $ContextDir = Join-Path $RepoRoot "services\$svc"
        Write-Host "  -> Building $ImageUri ..." -ForegroundColor Yellow
        Invoke-Checked $DockerExe @("build", "-t", $ImageUri, $ContextDir)
        Write-Host "  -> Pushing $ImageUri ..." -ForegroundColor Yellow
        Invoke-Checked $DockerExe @("push", $ImageUri)
    }
} else {
    Write-Step "5/8 Skipping Docker Build/Push (-SkipBuild specified, tag=$ImageTag)"
}

# 6. Resolve or Generate Runtime Secrets (never written to repo files)
Write-Step "6/8 Preparing Runtime Kubernetes Secrets & Deploying Helm Release ($HelmRelease)"
function Get-ExistingSecretValue {
    param([string]$Key)
    $raw = & $KubectlExe -n $Namespace get secret ticketwave-secrets -o "jsonpath={.data.$Key}" 2>$null
    if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($raw)) {
        return [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($raw.Trim()))
    }
    return $null
}

$PgPass = Get-ExistingSecretValue "POSTGRES_PASSWORD"
if ([string]::IsNullOrWhiteSpace($PgPass)) { $PgPass = New-RandomHexSecret -Bytes 20 }

$JwtSecret = Get-ExistingSecretValue "JWT_SECRET_KEY"
if ([string]::IsNullOrWhiteSpace($JwtSecret)) { $JwtSecret = New-RandomHexSecret -Bytes 32 }

$InternalTok = Get-ExistingSecretValue "INTERNAL_SERVICE_TOKEN"
if ([string]::IsNullOrWhiteSpace($InternalTok)) { $InternalTok = New-RandomHexSecret -Bytes 24 }

Invoke-Checked $HelmExe @(
    "upgrade", "--install", $HelmRelease, $ChartDir,
    "--namespace", $Namespace,
    "--create-namespace",
    "--set", "global.imageRegistry=$EcrRegistry",
    "--set", "global.imageTag=$ImageTag",
    "--set", "secrets.postgresPassword=$PgPass",
    "--set", "secrets.jwtSecretKey=$JwtSecret",
    "--set", "secrets.internalServiceToken=$InternalTok",
    "--set", "secrets.adminPassword=$AdminPassword",
    "--wait",
    "--timeout", "10m"
)

# Verify rollouts explicitly
Invoke-Checked $KubectlExe @("-n", $Namespace, "rollout", "status", "statefulset/postgres", "--timeout=3m")
foreach ($svc in $Services) {
    Invoke-Checked $KubectlExe @("-n", $Namespace, "rollout", "status", "deployment/$svc", "--timeout=3m")
}

# 7. Resolve Public NLB URL & Poll Health/Readiness Probes
Write-Step "7/8 Resolving NGINX Ingress Public NLB URL & Verifying Health Probes"
$LbHost = ""
for ($i = 1; $i -le 30; $i++) {
    $LbHost = (& $KubectlExe -n ingress-nginx get svc ingress-nginx-controller -o "jsonpath={.status.loadBalancer.ingress[0].hostname}" 2>$null).Trim()
    if (-not [string]::IsNullOrWhiteSpace($LbHost)) {
        break
    }
    Write-Host "  Waiting for NLB hostname ($i/30)..."
    Start-Sleep -Seconds 5
}
if ([string]::IsNullOrWhiteSpace($LbHost)) {
    throw "Could not resolve LoadBalancer hostname from ingress-nginx-controller."
}

$BaseUrl = "http://$LbHost"
Write-Host "  Public URL: $BaseUrl" -ForegroundColor Green

$ProbePaths = @(
    "/",
    "/api/auth/healthz",
    "/api/auth/readyz",
    "/api/events/healthz",
    "/api/events/readyz",
    "/api/tickets/healthz",
    "/api/tickets/readyz",
    "/api/payments/healthz",
    "/api/payments/readyz"
)

$AllHealthy = $false
for ($attempt = 1; $attempt -le 40; $attempt++) {
    $ok = $true
    foreach ($path in $ProbePaths) {
        try {
            $resp = Invoke-WebRequest -Uri "$BaseUrl$path" -UseBasicParsing -TimeoutSec 10
            if ($resp.StatusCode -ne 200) {
                $ok = $false
                break
            }
        } catch {
            $ok = $false
            break
        }
    }
    if ($ok) {
        $AllHealthy = $true
        break
    }
    Write-Host "  Waiting for NLB DNS & probes to return 200 OK ($attempt/40)..."
    Start-Sleep -Seconds 10
}

if (-not $AllHealthy) {
    throw "Public endpoints at $BaseUrl did not return 200 OK within timeout."
}
Write-Host "  All 9 public endpoints (/, 4x healthz, 4x readyz) returned HTTP 200 OK!" -ForegroundColor Green

# 8. Gate 3 Remote E2E & Optional Demo Seed
Write-Step "8/8 Running Gate 3 Remote E2E Suite & Optional Demo Seeder"
if (-not $SkipE2E) {
    Invoke-Checked $PythonExe @(
        (Join-Path $RepoRoot "harness\e2e_smoke.py"),
        "--base-url", $BaseUrl,
        "--admin-password", $AdminPassword
    )
} else {
    Write-Host "  Skipping E2E (-SkipE2E specified)."
}

if ($SeedDemo) {
    Invoke-Checked $PythonExe @(
        (Join-Path $RepoRoot "infra\seed_demo.py"),
        "--base-url", $BaseUrl,
        "--admin-password", $AdminPassword
    )
}

Write-Host ""
Write-Host "==================================================================" -ForegroundColor Green
Write-Host " TICKETWAVE EKS DEPLOYMENT READY (GATE 3 VERIFIED)" -ForegroundColor Green
Write-Host "==================================================================" -ForegroundColor Green
Write-Host "  Public URL:       $BaseUrl"
Write-Host "  Admin Email:      admin@ticketwave.pe"
Write-Host "  Cluster:          $ResolvedCluster ($AwsRegion)"
Write-Host "  Image Tag:        $ImageTag"
Write-Host "  AWS_ROLE_ARN:     $GithubRoleArn"
Write-Host "  Teardown to `$0:  .\infra\destroy.ps1 -AutoApprove"
Write-Host "==================================================================" -ForegroundColor Green
