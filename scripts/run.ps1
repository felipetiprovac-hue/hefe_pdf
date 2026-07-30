[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [string]$Pdf
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Ambiente virtual não encontrado. Crie .venv e instale requirements-dev.lock."
}

$env:PYTHONPATH = Join-Path $ProjectRoot "src"
$Arguments = @("-m", "hefe_pdf")
if ($Pdf) {
    $Arguments += (Resolve-Path -LiteralPath $Pdf).Path
}

Push-Location $ProjectRoot
try {
    & $Python @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "O HEFE PDF encerrou com código $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}
