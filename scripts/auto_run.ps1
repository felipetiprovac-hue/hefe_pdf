[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [string]$Pdf,

    [Parameter(Mandatory = $false)]
    [switch]$CheckOnly,

    [Parameter(Mandatory = $false)]
    [switch]$NoLaunch
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Distribution = Join-Path $ProjectRoot "dist\HefePDF"
$Executable = Join-Path $Distribution "HefePDF.exe"
$BuildStateScript = Join-Path $PSScriptRoot "build_state.ps1"
$TestScript = Join-Path $PSScriptRoot "test.ps1"
$BuildScript = Join-Path $PSScriptRoot "build.ps1"

. $BuildStateScript

$IsCurrent = Test-ProjectBuildCurrent `
    -ProjectRoot $ProjectRoot `
    -Distribution $Distribution

if ($CheckOnly) {
    if ($IsCurrent) {
        Write-Output "ATUALIZADO"
    }
    else {
        Write-Output "DESATUALIZADO"
    }
    return
}

if (-not $IsCurrent) {
    $RunningApplication = Get-Process -Name "HefePDF" -ErrorAction SilentlyContinue
    if ($RunningApplication) {
        throw "Feche o HEFE PDF antes de atualizar o executável."
    }

    Write-Host "Há alterações ainda não incluídas no executável." -ForegroundColor Yellow
    Write-Host "Validando o projeto antes do build..."
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $TestScript
    if ($LASTEXITCODE -ne 0) {
        throw "Os testes falharam. O executável anterior foi preservado."
    }

    Write-Host "Gerando o executável atualizado..."
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $BuildScript
    if ($LASTEXITCODE -ne 0) {
        throw "O build falhou. Consulte as mensagens anteriores."
    }

    $IsCurrent = Test-ProjectBuildCurrent `
        -ProjectRoot $ProjectRoot `
        -Distribution $Distribution
    if (-not $IsCurrent) {
        throw "O build terminou, mas a assinatura não corresponde ao código atual."
    }
    Write-Host "Executável atualizado com sucesso." -ForegroundColor Green
}
else {
    Write-Host "O executável já corresponde à versão atual." -ForegroundColor Green
}

if ($NoLaunch) {
    return
}

$Arguments = @()
if ($Pdf) {
    $Arguments += (Resolve-Path -LiteralPath $Pdf).Path
}
if ($Arguments.Count -gt 0) {
    Start-Process -FilePath $Executable -ArgumentList $Arguments -WindowStyle Normal
}
else {
    Start-Process -FilePath $Executable -WindowStyle Normal
}
