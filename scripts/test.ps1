[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$PrivateTempRoot = Join-Path $ProjectRoot "tmp"
$TestTempDirectory = Join-Path `
    $PrivateTempRoot ("pytest-script-" + [guid]::NewGuid().ToString("N"))

if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Ambiente virtual não encontrado. Crie .venv e instale requirements-dev.lock."
}

function Invoke-PythonCheck {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)

    & $Python @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "A verificação falhou: python $($Arguments -join ' ')"
    }
}

New-Item -ItemType Directory -Path $TestTempDirectory -Force | Out-Null
$env:QT_QPA_PLATFORM = "offscreen"
Push-Location $ProjectRoot
try {
    Invoke-PythonCheck -m ruff check .
    Invoke-PythonCheck -m ruff format --check .
    Invoke-PythonCheck -m pytest --basetemp $TestTempDirectory
}
finally {
    Pop-Location
    if (Test-Path -LiteralPath $TestTempDirectory -PathType Container) {
        $ResolvedPrivateTemp = (Resolve-Path -LiteralPath $PrivateTempRoot).Path
        $ResolvedTestTemp = (Resolve-Path -LiteralPath $TestTempDirectory).Path
        $ExpectedPrefix = "$ResolvedPrivateTemp$([System.IO.Path]::DirectorySeparatorChar)"
        if (-not $ResolvedTestTemp.StartsWith(
            $ExpectedPrefix,
            [System.StringComparison]::OrdinalIgnoreCase
        )) {
            throw "A pasta temporária dos testes ficou fora do diretório permitido."
        }
        Remove-Item -LiteralPath $ResolvedTestTemp -Recurse -Force
    }
}
