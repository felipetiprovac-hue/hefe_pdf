[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [string]$InnoSetupCompilerPath,

    [Parameter(Mandatory = $false)]
    [string]$AppVersion
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Distribution = Join-Path $ProjectRoot "dist\HefePDF"
$InstallerScript = Join-Path $ProjectRoot "installer\HefePDF.iss"
$InstallerOutput = Join-Path $ProjectRoot "dist\installer"

. (Join-Path $PSScriptRoot "build_state.ps1")

function Resolve-InnoSetupCompiler {
    param([string]$RequestedPath)

    if ($RequestedPath) {
        return (Resolve-Path -LiteralPath $RequestedPath -ErrorAction Stop).Path
    }

    $Command = Get-Command "iscc.exe" -ErrorAction SilentlyContinue
    if ($Command) {
        return $Command.Source
    }

    $Candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
    )
    foreach ($Candidate in $Candidates) {
        if (Test-Path -LiteralPath $Candidate -PathType Leaf) {
            return $Candidate
        }
    }

    throw (
        "O compilador do Inno Setup 6 (ISCC.exe) nao foi encontrado. " +
        "Instale o Inno Setup 6 ou informe -InnoSetupCompilerPath."
    )
}

function Resolve-ProjectVersion {
    if ($AppVersion) {
        return $AppVersion
    }

    $PyProject = Join-Path $ProjectRoot "pyproject.toml"
    foreach ($Line in Get-Content -LiteralPath $PyProject) {
        if ($Line -match '^\s*version\s*=\s*"([^"]+)"\s*$') {
            return $Matches[1]
        }
    }
    throw "Nao foi possivel ler a versao em pyproject.toml."
}

if (-not (Test-Path -LiteralPath $Distribution -PathType Container)) {
    throw "A distribuicao dist\HefePDF nao foi encontrada. Execute scripts\build.ps1 primeiro."
}

if (-not (Test-ProjectBuildCurrent -ProjectRoot $ProjectRoot -Distribution $Distribution)) {
    throw (
        "A distribuicao dist\HefePDF esta ausente ou desatualizada. " +
        "Execute scripts\build.ps1 antes de gerar o instalador."
    )
}

$RequiredArtifacts = @(
    "HefePDF.exe",
    "install_virtual_printer.ps1",
    "uninstall_virtual_printer.ps1",
    "run_virtual_printer_receiver.ps1"
)
foreach ($Artifact in $RequiredArtifacts) {
    $Path = Join-Path $Distribution $Artifact
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Artefato obrigatorio ausente em dist\HefePDF: $Artifact"
    }
}

New-Item -ItemType Directory -Path $InstallerOutput -Force | Out-Null

$Compiler = Resolve-InnoSetupCompiler -RequestedPath $InnoSetupCompilerPath
$Version = Resolve-ProjectVersion
$Arguments = @(
    "/Qp",
    "/O$InstallerOutput",
    "/DAppVersion=$Version",
    "/DSourceDir=$Distribution",
    $InstallerScript
)

& $Compiler @Arguments
if ($LASTEXITCODE -ne 0) {
    throw "A geracao do instalador falhou com codigo $LASTEXITCODE."
}

$InstallerPath = Join-Path $InstallerOutput "HefePDF-Setup-$Version.exe"
if (-not (Test-Path -LiteralPath $InstallerPath -PathType Leaf)) {
    throw "O instalador nao foi criado no destino esperado: $InstallerPath"
}

Write-Host "Instalador criado em $InstallerPath" -ForegroundColor Green
