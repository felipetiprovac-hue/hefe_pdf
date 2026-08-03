[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [string]$TargetLocalAppData,

    [Parameter(Mandatory = $false)]
    [string]$TargetTempDirectory,

    [Parameter(Mandatory = $false)]
    [string]$TargetStartupDirectory,

    [Parameter(Mandatory = $false)]
    [switch]$Elevated
)

$ErrorActionPreference = "Stop"
$PrinterName = "HEFE PDF"
$DriverName = "Microsoft Print To PDF"
$PortName = "\\.\pipe\HefePdfVirtualPrinter"
$LegacyPackageName = "HefePdf.PrintSupport"
$LegacyPackageFamilyName = "HefePdf.PrintSupport_va9mr4tk3ysqy"
$ReceiverTaskName = "HEFE PDF - Receptor"
$ReceiverLauncherName = "HEFE PDF - Receptor.vbs"

function Test-IsAdministrator {
    $Identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $Principal = [Security.Principal.WindowsPrincipal]::new($Identity)
    return $Principal.IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator
    )
}

function Test-OwnedPrinter {
    param($Printer)

    if (-not $Printer) {
        return $false
    }
    return (
        (
            $Printer.DriverName -ieq $DriverName -and
            $Printer.PortName -ieq $PortName
        ) -or (
            $Printer.DriverName -ieq "Microsoft Virtual Print Class Driver" -and
            $Printer.PortName -like "$LegacyPackageFamilyName*"
        ) -or (
            $Printer.DriverName -ieq $DriverName -and
            (
                $Printer.PortName -ieq "PORTPROMPT:" -or
                $Printer.PortName -like "*hefe-printer-spool.pdf"
            )
        )
    )
}

if (-not $TargetLocalAppData) {
    $TargetLocalAppData = $env:LOCALAPPDATA
}
if (-not $TargetTempDirectory) {
    $TargetTempDirectory = $env:TEMP
}
if (-not $TargetStartupDirectory) {
    $TargetStartupDirectory = [Environment]::GetFolderPath("Startup")
}
if (-not $TargetLocalAppData -or -not $TargetTempDirectory -or -not $TargetStartupDirectory) {
    throw "Nao foi possivel localizar as pastas do usuario atual."
}

if (-not (Test-IsAdministrator)) {
    $ElevationArguments = @(
        "-NoProfile"
        "-ExecutionPolicy"
        "Bypass"
        "-File"
        "`"$PSCommandPath`""
        "-TargetLocalAppData"
        "`"$TargetLocalAppData`""
        "-TargetTempDirectory"
        "`"$TargetTempDirectory`""
        "-TargetStartupDirectory"
        "`"$TargetStartupDirectory`""
        "-Elevated"
    )
    $ElevatedProcess = Start-Process `
        -FilePath "powershell.exe" `
        -ArgumentList $ElevationArguments `
        -Verb RunAs `
        -Wait `
        -WindowStyle Hidden `
        -PassThru
    if ($ElevatedProcess.ExitCode -ne 0) {
        throw "A remocao da impressora HEFE PDF nao foi concluida."
    }
    Write-Host "Impressora HEFE PDF removida." -ForegroundColor Green
    return
}

$ConfigPath = Join-Path $TargetLocalAppData "HefePDF\virtual-printer.json"
$ReceiverLauncher = Join-Path $TargetLocalAppData "HefePDF\$ReceiverLauncherName"
$StartupShortcut = Join-Path $TargetStartupDirectory "HEFE PDF - Receptor de impressão.lnk"
$CaptureDirectory = Join-Path $TargetTempDirectory "HefePDF\printer-capture"
$InstalledApplication = Join-Path $PSScriptRoot "HefePDF.exe"

$ExistingReceiverTask = Get-ScheduledTask `
    -TaskName $ReceiverTaskName `
    -ErrorAction SilentlyContinue
if ($ExistingReceiverTask) {
    Stop-ScheduledTask -TaskName $ReceiverTaskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask `
        -TaskName $ReceiverTaskName `
        -Confirm:$false `
        -ErrorAction SilentlyContinue
}

if (Test-Path -LiteralPath $InstalledApplication -PathType Leaf) {
    $ResolvedApplication = (Resolve-Path -LiteralPath $InstalledApplication).Path
    Get-CimInstance Win32_Process -Filter "Name='HefePDF.exe'" |
        Where-Object {
            $_.ExecutablePath -eq $ResolvedApplication -and
            $_.CommandLine -like "*--print-receiver*"
        } |
        ForEach-Object {
            Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        }
}

$ExistingPrinter = Get-Printer -Name $PrinterName -ErrorAction SilentlyContinue
if ($ExistingPrinter -and -not (Test-OwnedPrinter -Printer $ExistingPrinter)) {
    throw (
        "A impressora chamada '$PrinterName' nao pertence a esta instalacao. " +
        "Ela foi preservada."
    )
}
if ($ExistingPrinter) {
    Remove-Printer -Name $PrinterName
}

Get-AppxPackage -Name $LegacyPackageName -ErrorAction SilentlyContinue |
    Remove-AppxPackage -ErrorAction SilentlyContinue

$ExistingPort = Get-PrinterPort -Name $PortName -ErrorAction SilentlyContinue
if ($ExistingPort) {
    $PortInUse = Get-Printer | Where-Object { $_.PortName -ieq $PortName }
    if (-not $PortInUse) {
        Remove-PrinterPort -Name $PortName
    }
}

Remove-Item -LiteralPath $ConfigPath -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $ReceiverLauncher -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $StartupShortcut -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $CaptureDirectory -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "Componentes da impressora HEFE PDF removidos." -ForegroundColor Green
