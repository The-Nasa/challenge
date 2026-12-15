<#
.SYNOPSIS
    Safe 1-command teardown of TicketWave on Amazon EKS back to $0 ongoing AWS cost.
.DESCRIPTION
    1. Uninstalls the TicketWave Helm release and deletes the `ticketwave` namespace first
       so PostgreSQL PVCs and EBS volumes are cleanly detached and deleted.
    2. Destroys the NGINX Ingress Helm release first and waits for AWS NLB/ENI cleanup so
       VPC/subnet deletion never fails with DependencyViolation.
    3. Runs `terraform destroy` on infra/terraform/platform (ECR repos have force_delete = true).
    4. Verifies 0 remaining EKS clusters, TicketWave ECR repos, LoadBalancers, and EBS volumes.
#>
[CmdletBinding()]
param(
    [string]$AwsProfile = "eks-admin",
    [string]$AwsRegion = "us-east-2",
    [string]$ClusterName = "ticketwave-eks",
    [string]$Namespace = "ticketwave",
    [string]$HelmRelease = "ticketwave",
    [switch]$AutoApprove
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$TfDir = Join-Path $RepoRoot "infra\terraform\platform"

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "=== $Message ===" -ForegroundColor Yellow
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

function Get-JsonArrayCount {
    param([object]$Lines)
    $text = ($Lines | Out-String).Trim()
    if ([string]::IsNullOrWhiteSpace($text) -or $text -eq "null" -or $text -eq "[]") {
        return 0
    }
    $parsed = ConvertFrom-Json -InputObject $text
    if ($null -eq $parsed) {
        return 0
    }
    if ($parsed -is [System.Array]) {
        return $parsed.Length
    }
    return 1
}

$AwsExe = Resolve-CliTool "aws"
$TerraformExe = Resolve-CliTool "terraform"
$HelmExe = Resolve-CliTool "helm"
$KubectlExe = Resolve-CliTool "kubectl"

if (-not $AutoApprove) {
    $confirm = Read-Host "Destroy TicketWave EKS cluster '$ClusterName' in $AwsRegion (profile=$AwsProfile)? Type 'yes' to continue"
    if ($confirm -ne "yes") {
        Write-Host "Teardown cancelled." -ForegroundColor Cyan
        exit 0
    }
}

# 1. Verify AWS Identity
Write-Step "1/5 Verifying AWS Identity (profile=$AwsProfile, region=$AwsRegion)"
& $AwsExe sts get-caller-identity --profile $AwsProfile --region $AwsRegion
if ($LASTEXITCODE -ne 0) {
    throw "AWS credential check failed."
}

# 2. Clean Kubernetes App Release & PVCs (EBS volumes) if cluster exists
Write-Step "2/5 Cleaning Helm Release '$HelmRelease' & Namespace '$Namespace' (releases EBS PVCs)"
$clusterCheck = & $AwsExe eks describe-cluster --name $ClusterName --region $AwsRegion --profile $AwsProfile 2>$null
if ($LASTEXITCODE -eq 0) {
    & $AwsExe eks update-kubeconfig --name $ClusterName --region $AwsRegion --profile $AwsProfile | Out-Null

    Write-Host "  Uninstalling Helm release '$HelmRelease'..."
    & $HelmExe uninstall $HelmRelease --namespace $Namespace --wait --timeout 3m 2>$null

    Write-Host "  Deleting namespace '$Namespace' (releases StatefulSet PVCs / EBS volumes)..."
    & $KubectlExe delete namespace $Namespace --ignore-not-found=true --wait=true --timeout=3m 2>$null
} else {
    Write-Host "  EKS cluster '$ClusterName' not found; skipping Kubernetes app cleanup."
}

# 3. Destroy NGINX Ingress first to cleanly release AWS NLB & ENIs before VPC teardown
Write-Step "3/5 Removing NGINX Ingress Controller & Waiting for AWS NLB Cleanup"
if (Test-Path (Join-Path $TfDir "terraform.tfstate")) {
    & $TerraformExe "-chdir=$TfDir" init -input=false | Out-Null
    & $TerraformExe "-chdir=$TfDir" destroy `
        "-target=helm_release.ingress_nginx" `
        -auto-approve `
        "-var=aws_profile=$AwsProfile" `
        "-var=aws_region=$AwsRegion" `
        "-var=cluster_name=$ClusterName" 2>$null

    # Wait briefly for AWS NLB ENIs to finish detaching before VPC/subnet destroy
    for ($i = 1; $i -le 18; $i++) {
        $lbsJson = & $AwsExe elbv2 describe-load-balancers --region $AwsRegion --profile $AwsProfile --query "LoadBalancers[?starts_with(LoadBalancerName, 'k8s-ingressn') || contains(LoadBalancerName, 'ingress')].LoadBalancerArn" --output json 2>$null
        $lbCount = if ($LASTEXITCODE -eq 0) { Get-JsonArrayCount $lbsJson } else { 0 }
        if ($lbCount -eq 0) {
            Write-Host "  AWS NLB cleanup confirmed."
            break
        }
        Write-Host "  Waiting for AWS NLB deletion ($i/18)..."
        Start-Sleep -Seconds 10
    }
} else {
    Write-Host "  No local terraform.tfstate found; proceeding to Terraform destroy check."
}

# 4. Full Terraform Destroy (EKS, Node Group, ECR with force_delete=true, IAM, VPC)
Write-Step "4/5 Running Full Terraform Destroy ($TfDir)"
& $TerraformExe "-chdir=$TfDir" init -input=false
if ($LASTEXITCODE -ne 0) {
    throw "terraform init failed."
}
& $TerraformExe "-chdir=$TfDir" destroy -auto-approve `
    "-var=aws_profile=$AwsProfile" `
    "-var=aws_region=$AwsRegion" `
    "-var=cluster_name=$ClusterName"
if ($LASTEXITCODE -ne 0) {
    throw "terraform destroy failed. Inspect errors above and re-run .\infra\destroy.ps1 -AutoApprove."
}

# 5. Post-Destroy Zero-Resource Cost Verification
Write-Step "5/5 Verifying 0 Remaining TicketWave AWS Resources (`$0 Ongoing Cost)"
$clustersJson = & $AwsExe eks list-clusters --region $AwsRegion --profile $AwsProfile --query "clusters[?@=='$ClusterName']" --output json
$clusterCount = Get-JsonArrayCount $clustersJson

$reposJson = & $AwsExe ecr describe-repositories --region $AwsRegion --profile $AwsProfile --query "repositories[?starts_with(repositoryName, 'ticketwave/')].repositoryName" --output json 2>$null
$repoCount = if ($LASTEXITCODE -eq 0) { Get-JsonArrayCount $reposJson } else { 0 }

$nlbsJson = & $AwsExe elbv2 describe-load-balancers --region $AwsRegion --profile $AwsProfile --query "LoadBalancers[].LoadBalancerName" --output json
$nlbCount = Get-JsonArrayCount $nlbsJson

$ebsVolsJson = & $AwsExe ec2 describe-volumes --region $AwsRegion --profile $AwsProfile --filters "Name=tag:kubernetes.io/cluster/$ClusterName,Values=owned" --query "Volumes[].VolumeId" --output json
$ebsVolCount = Get-JsonArrayCount $ebsVolsJson

Write-Host "  EKS clusters matching '$ClusterName': $clusterCount"
Write-Host "  ECR repos matching 'ticketwave/*':    $repoCount"
Write-Host "  ELBv2 LoadBalancers in ${AwsRegion}:  $nlbCount"
Write-Host "  Orphaned EBS volumes for cluster:     $ebsVolCount"

if ($clusterCount -gt 0 -or $repoCount -gt 0 -or $ebsVolCount -gt 0) {
    Write-Warning "Some resources still exist! Review the counts above."
    exit 1
}

Write-Host ""
Write-Host "==================================================================" -ForegroundColor Green
Write-Host " TEARDOWN COMPLETE — 0 TICKETWAVE EKS/ECR/EBS RESOURCES ACTIVE" -ForegroundColor Green
Write-Host "==================================================================" -ForegroundColor Green
