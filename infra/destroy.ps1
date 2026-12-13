param(
    [string]$AwsProfile = "eks-admin",
    [string]$AwsRegion = "us-east-2",
    [switch]$AutoApprove
)

$ErrorActionPreference = "Stop"

$env:AWS_PROFILE = $AwsProfile
$env:AWS_REGION = $AwsRegion

$tfDir = Join-Path $PSScriptRoot "terraform"
if (-not (Test-Path $tfDir)) {
    throw "No se encontro el directorio Terraform: $tfDir"
}

Write-Host "Verificando credenciales AWS (perfil: $AwsProfile, region: $AwsRegion)..." -ForegroundColor Cyan
aws sts get-caller-identity --profile $AwsProfile --region $AwsRegion | Out-Host
if ($LASTEXITCODE -ne 0) {
    throw "Credenciales AWS invalidas o expiradas. Ejecuta 'aws login' o verifica el perfil '$AwsProfile'."
}

Push-Location $tfDir
try {
    # Si la llave publica efimera ya fue borrada localmente, crear un placeholder temporal solo para que Terraform evalue la variable en destroy
    $pubKeyPath = Join-Path $tfDir "pension_ec2.pem.pub"
    $createdTempPub = $false
    if (-not (Test-Path $pubKeyPath)) {
        Set-Content -Path $pubKeyPath -Value "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPlaceholderForTerraformDestroyOnly destroy@local" -NoNewline
        $createdTempPub = $true
    }

    $argsList = @(
        "destroy",
        "-var=aws_profile=$AwsProfile",
        "-var=aws_region=$AwsRegion",
        "-var=allowed_ssh_cidr=127.0.0.1/32"
    )
    if ($AutoApprove) {
        $argsList += "-auto-approve"
    }

    Write-Host "Ejecutando terraform destroy en $tfDir..." -ForegroundColor Yellow
    & terraform @argsList
    if ($LASTEXITCODE -ne 0) {
        throw "terraform destroy fallo con codigo $LASTEXITCODE"
    }

    if ($createdTempPub -and (Test-Path $pubKeyPath)) {
        Remove-Item -Force $pubKeyPath
    }

    Write-Host "Infraestructura AWS destruida correctamente." -ForegroundColor Green
}
finally {
    Pop-Location
}
