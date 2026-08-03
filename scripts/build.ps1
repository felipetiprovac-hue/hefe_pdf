[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Ambiente virtual nao encontrado. Crie .venv e instale requirements-dev.lock."
}

. (Join-Path $PSScriptRoot "build_state.ps1")

$PyInstallerArguments = @(
    "-m"
    "PyInstaller"
    "--noconfirm"
    "--clean"
    "--windowed"
    "--icon"
    "src\hefe_pdf\resources\assets\haf_pdf_mark.ico"
    "--onedir"
    "--name"
    "HefePDF"
    "--specpath"
    "build"
    "--workpath"
    "build\pyinstaller"
    "--paths"
    "src"
    "--collect-submodules"
    "PySide6.QtPdf"
    "--collect-submodules"
    "PySide6.QtPdfWidgets"
    "--collect-data"
    "hefe_pdf"
    "scripts\launcher.py"
)

$DistributionApplication = Join-Path $ProjectRoot "dist\HefePDF\HefePDF.exe"
$ReceiverTaskName = "HEFE PDF - Receptor"
$ReceiverTask = Get-ScheduledTask `
    -TaskName $ReceiverTaskName `
    -ErrorAction SilentlyContinue
$ReceiverTaskWasRunning = $false
if ($ReceiverTask) {
    $TaskTargetsDistribution = [bool](
        $ReceiverTask.Actions |
            Where-Object { $_.Arguments -like "*$DistributionApplication*" }
    )
    if ($TaskTargetsDistribution -and $ReceiverTask.State -eq "Running") {
        $ReceiverTaskWasRunning = $true
        Stop-ScheduledTask -TaskName $ReceiverTaskName -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 500
    }
}
$ReceiverProcesses = Get-CimInstance Win32_Process -Filter "Name='HefePDF.exe'" |
    Where-Object {
        $_.ExecutablePath -eq $DistributionApplication -and
        $_.CommandLine -like "*--print-receiver*"
    }
$ReceiverWasRunning = [bool]$ReceiverProcesses
foreach ($ReceiverProcess in $ReceiverProcesses) {
    Stop-Process -Id $ReceiverProcess.ProcessId -Force -ErrorAction SilentlyContinue
}
if ($ReceiverWasRunning) {
    Start-Sleep -Milliseconds 500
}

Push-Location $ProjectRoot
try {
    & $Python @PyInstallerArguments
    if ($LASTEXITCODE -ne 0) {
        throw "O build do HefePDF falhou com codigo $LASTEXITCODE."
    }

    $Distribution = Join-Path $ProjectRoot "dist\HefePDF"
    Copy-Item -LiteralPath "README.md" -Destination $Distribution -Force
    Copy-Item -LiteralPath "THIRD_PARTY_NOTICES.md" -Destination $Distribution -Force
    Copy-Item -LiteralPath "requirements.lock" -Destination $Distribution -Force
    Copy-Item `
        -LiteralPath "scripts\install_virtual_printer.ps1" `
        -Destination $Distribution `
        -Force
    Copy-Item `
        -LiteralPath "scripts\uninstall_virtual_printer.ps1" `
        -Destination $Distribution `
        -Force
    Copy-Item `
        -LiteralPath "scripts\run_virtual_printer_receiver.ps1" `
        -Destination $Distribution `
        -Force

    $LicenseDirectory = Join-Path $Distribution "licenses\pypdf"
    New-Item -ItemType Directory -Path $LicenseDirectory -Force | Out-Null
    $PypdfMetadata = Get-ChildItem `
        -LiteralPath ".venv\Lib\site-packages" `
        -Directory `
        -Filter "pypdf-*.dist-info" |
        Select-Object -First 1
    if ($PypdfMetadata) {
        $PypdfLicense = Join-Path $PypdfMetadata.FullName "licenses\LICENSE"
        if (Test-Path -LiteralPath $PypdfLicense -PathType Leaf) {
            Copy-Item -LiteralPath $PypdfLicense -Destination $LicenseDirectory -Force
        }
    }

    Write-ProjectBuildFingerprint `
        -ProjectRoot $ProjectRoot `
        -Distribution $Distribution

    Write-Host "Build criado em dist\HefePDF." -ForegroundColor Green
}
finally {
    Pop-Location
    if (
        $ReceiverTaskWasRunning -and
        (Get-ScheduledTask -TaskName $ReceiverTaskName -ErrorAction SilentlyContinue)
    ) {
        Start-ScheduledTask -TaskName $ReceiverTaskName
    }
    elseif (
        $ReceiverWasRunning -and
        (Test-Path -LiteralPath $DistributionApplication -PathType Leaf)
    ) {
        Start-Process `
            -FilePath $DistributionApplication `
            -ArgumentList "--print-receiver" `
            -WorkingDirectory (Split-Path -Parent $DistributionApplication) `
            -WindowStyle Hidden
    }
}
