[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [string]$ApplicationPath,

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
$ConfigVersion = 4
$MinimumWindowsBuild = 22000
$LegacyPackageName = "HefePdf.PrintSupport"
$LegacyPackageFamilyName = "HefePdf.PrintSupport_va9mr4tk3ysqy"
$ReceiverTaskName = "HEFE PDF - Receptor"
$ReceiverLauncherName = "HEFE PDF - Receptor.vbs"
$SupervisorScriptName = "run_virtual_printer_receiver.ps1"

function Test-IsAdministrator {
    $Identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $Principal = [Security.Principal.WindowsPrincipal]::new($Identity)
    return $Principal.IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator
    )
}

function Resolve-HefePdfApplication {
    param([string]$RequestedPath)

    if ($RequestedPath) {
        return (Resolve-Path -LiteralPath $RequestedPath -ErrorAction Stop).Path
    }
    $BesideScript = Join-Path $PSScriptRoot "HefePDF.exe"
    if (Test-Path -LiteralPath $BesideScript -PathType Leaf) {
        return (Resolve-Path -LiteralPath $BesideScript).Path
    }
    $ProjectRoot = Split-Path -Parent $PSScriptRoot
    $DevelopmentBuild = Join-Path $ProjectRoot "dist\HefePDF\HefePDF.exe"
    if (Test-Path -LiteralPath $DevelopmentBuild -PathType Leaf) {
        return (Resolve-Path -LiteralPath $DevelopmentBuild).Path
    }
    throw "HefePDF.exe nao foi encontrado. Gere o build ou informe -ApplicationPath."
}

function ConvertTo-VbsStringLiteral {
    param([string]$Value)

    return '"' + ($Value -replace '"', '""') + '"'
}

function Write-ReceiverLauncher {
    param(
        [string]$LauncherPath,
        [string]$PowerShellPath,
        [string]$SupervisorScript,
        [string]$ApplicationPath,
        [string]$ConfigurationPath
    )

    $Command = @(
        "`"$PowerShellPath`""
        "-NoProfile"
        "-ExecutionPolicy Bypass"
        "-WindowStyle Hidden"
        "-File `"$SupervisorScript`""
        "-ApplicationPath `"$ApplicationPath`""
        "-ConfigurationPath `"$ConfigurationPath`""
    ) -join " "
    $LauncherSource = @(
        'Set Shell = CreateObject("WScript.Shell")'
        "Command = $(ConvertTo-VbsStringLiteral -Value $Command)"
        'WScript.Quit Shell.Run(Command, 0, True)'
    ) -join "`r`n"
    $UnicodeWithBom = [Text.UnicodeEncoding]::new($false, $true)
    [IO.File]::WriteAllText(
        $LauncherPath,
        $LauncherSource + "`r`n",
        $UnicodeWithBom
    )
}

function Add-PrivateDirectoryAcl {
    param(
        [string]$Path,
        [string]$UserSid
    )

    New-Item -ItemType Directory -Path $Path -Force | Out-Null
    $Security = [Security.AccessControl.DirectorySecurity]::new()
    $Security.SetAccessRuleProtection($true, $false)
    $Inheritance = [Security.AccessControl.InheritanceFlags]"ContainerInherit, ObjectInherit"
    $Propagation = [Security.AccessControl.PropagationFlags]::None
    $Access = [Security.AccessControl.AccessControlType]::Allow
    foreach ($Sid in @($UserSid, "S-1-5-18", "S-1-5-32-544")) {
        $Identity = [Security.Principal.SecurityIdentifier]::new($Sid)
        $Rule = [Security.AccessControl.FileSystemAccessRule]::new(
            $Identity,
            [Security.AccessControl.FileSystemRights]::FullControl,
            $Inheritance,
            $Propagation,
            $Access
        )
        $Security.AddAccessRule($Rule)
    }
    Set-Acl -LiteralPath $Path -AclObject $Security
}

function Test-OwnedPrinter {
    param($Printer)

    if (-not $Printer) {
        return $false
    }
    $OwnedTcpPrinter = (
        $Printer.DriverName -ieq $DriverName -and
        $Printer.PortName -ieq $PortName
    )
    $OwnedModernPrinter = (
        $Printer.DriverName -ieq "Microsoft Virtual Print Class Driver" -and
        $Printer.PortName -like "$LegacyPackageFamilyName*"
    )
    $OwnedFilePrinter = (
        $Printer.DriverName -ieq $DriverName -and
        (
            $Printer.PortName -ieq "PORTPROMPT:" -or
            $Printer.PortName -like "*hefe-printer-spool.pdf"
        )
    )
    return $OwnedTcpPrinter -or $OwnedModernPrinter -or $OwnedFilePrinter
}

function Remove-OwnedPrinterState {
    $ExistingPrinter = Get-Printer -Name $PrinterName -ErrorAction SilentlyContinue
    if ($ExistingPrinter -and -not (Test-OwnedPrinter -Printer $ExistingPrinter)) {
        throw (
            "Ja existe uma impressora chamada '$PrinterName' que nao pertence " +
            "ao HEFE PDF. Ela foi preservada."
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
}

function Enable-MicrosoftPrintToPdf {
    $FeatureName = "Printing-PrintToPDFServices-Features"
    $Feature = Get-WindowsOptionalFeature -Online -FeatureName $FeatureName
    if ($Feature.State -ne "Enabled") {
        $FeatureResult = Enable-WindowsOptionalFeature `
            -Online `
            -FeatureName $FeatureName `
            -All `
            -NoRestart
        if ($FeatureResult.RestartNeeded) {
            throw (
                "O componente Microsoft Print to PDF foi habilitado, mas o Windows " +
                "precisa ser reiniciado antes de concluir a impressora HEFE PDF."
            )
        }
    }

    if (-not (Get-PrinterDriver -Name $DriverName -ErrorAction SilentlyContinue)) {
        Add-PrinterDriver -Name $DriverName
    }
    if (-not (Get-PrinterDriver -Name $DriverName -ErrorAction SilentlyContinue)) {
        throw "O driver nativo Microsoft Print to PDF nao esta disponivel."
    }
}

$ResolvedApplication = Resolve-HefePdfApplication -RequestedPath $ApplicationPath
if ([IO.Path]::GetFileName($ResolvedApplication) -ine "HefePDF.exe") {
    throw "O aplicativo informado deve ser o executavel HefePDF.exe."
}
$SupervisorScript = Join-Path `
    (Split-Path -Parent $ResolvedApplication) `
    $SupervisorScriptName
if (-not (Test-Path -LiteralPath $SupervisorScript -PathType Leaf)) {
    throw "O supervisor do receptor da impressora nao foi encontrado."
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

$CurrentBuild = [int](
    Get-ItemPropertyValue `
        -LiteralPath "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion" `
        -Name "CurrentBuildNumber"
)
if ($CurrentBuild -lt $MinimumWindowsBuild) {
    throw "A impressora HEFE PDF requer Windows 11 21H2 ou superior."
}

if (-not (Test-IsAdministrator)) {
    $ElevationArguments = @(
        "-NoProfile"
        "-ExecutionPolicy"
        "Bypass"
        "-File"
        "`"$PSCommandPath`""
        "-ApplicationPath"
        "`"$ResolvedApplication`""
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
        throw "A instalacao da impressora HEFE PDF nao foi concluida."
    }
    $RegisteredTask = Get-ScheduledTask `
        -TaskName $ReceiverTaskName `
        -ErrorAction SilentlyContinue
    if (-not $RegisteredTask) {
        $ConfigPath = Join-Path $TargetLocalAppData "HefePDF\virtual-printer.json"
        $ReceiverLauncher = Join-Path `
            $TargetLocalAppData `
            "HefePDF\$ReceiverLauncherName"
        if (Test-Path -LiteralPath $ReceiverLauncher -PathType Leaf) {
            $WScriptPath = Join-Path $env:SystemRoot "System32\wscript.exe"
            Start-Process `
                -FilePath $WScriptPath `
                -ArgumentList "//B", "`"$ReceiverLauncher`"" `
                -WorkingDirectory (Split-Path -Parent $ResolvedApplication) `
                -WindowStyle Hidden
        }
    }
    Write-Host "Impressora HEFE PDF instalada e receptor iniciado." -ForegroundColor Green
    return
}

$TargetUserSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$PrivateTempDirectory = Join-Path $TargetTempDirectory "HefePDF"
$CaptureDirectory = Join-Path $PrivateTempDirectory "printer-capture"
$ApplicationDataDirectory = Join-Path $TargetLocalAppData "HefePDF"
$ConfigPath = Join-Path $ApplicationDataDirectory "virtual-printer.json"
$ReceiverLauncher = Join-Path $ApplicationDataDirectory $ReceiverLauncherName
$StartupShortcut = Join-Path $TargetStartupDirectory "HEFE PDF - Receptor de impressão.lnk"

Add-PrivateDirectoryAcl -Path $PrivateTempDirectory -UserSid $TargetUserSid
New-Item -ItemType Directory -Path $CaptureDirectory -Force | Out-Null
New-Item -ItemType Directory -Path $ApplicationDataDirectory -Force | Out-Null
New-Item -ItemType Directory -Path $TargetStartupDirectory -Force | Out-Null

Remove-Item -LiteralPath $StartupShortcut -Force -ErrorAction SilentlyContinue
$ExistingReceiverTask = Get-ScheduledTask `
    -TaskName $ReceiverTaskName `
    -ErrorAction SilentlyContinue
if ($ExistingReceiverTask) {
    Stop-ScheduledTask -TaskName $ReceiverTaskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $ReceiverTaskName -Confirm:$false
}
Get-CimInstance Win32_Process -Filter "Name='HefePDF.exe'" |
    Where-Object {
        $_.ExecutablePath -eq $ResolvedApplication -and
        $_.CommandLine -like "*--print-receiver*"
    } |
    ForEach-Object {
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    }

Remove-OwnedPrinterState
Enable-MicrosoftPrintToPdf

$ExistingPort = Get-PrinterPort -Name $PortName -ErrorAction SilentlyContinue
if ($ExistingPort) {
    throw "A porta '$PortName' ja existe e nao pertence ao HEFE PDF."
}
Add-PrinterPort `
    -Name $PortName
Add-Printer `
    -Name $PrinterName `
    -DriverName $DriverName `
    -PortName $PortName
Set-Printer `
    -Name $PrinterName `
    -Comment "Impressora virtual local do HEFE PDF"

$InstalledPrinter = Get-Printer -Name $PrinterName -ErrorAction Stop
if (
    $InstalledPrinter.DriverName -ine $DriverName -or
    $InstalledPrinter.PortName -ine $PortName
) {
    throw "A fila da impressora HEFE PDF nao foi criada corretamente."
}

$Configuration = [ordered]@{
    version = $ConfigVersion
    printer_name = $PrinterName
    transport = "named_pipe"
    pipe_name = $PortName
    capture_directory = $CaptureDirectory
}
$ConfigurationJson = $Configuration | ConvertTo-Json
$Utf8WithoutBom = [Text.UTF8Encoding]::new($false)
$TemporaryConfig = "$ConfigPath.tmp"
[IO.File]::WriteAllText($TemporaryConfig, $ConfigurationJson, $Utf8WithoutBom)
Move-Item -LiteralPath $TemporaryConfig -Destination $ConfigPath -Force

$PowerShellPath = Join-Path `
    $env:SystemRoot `
    "System32\WindowsPowerShell\v1.0\powershell.exe"
Write-ReceiverLauncher `
    -LauncherPath $ReceiverLauncher `
    -PowerShellPath $PowerShellPath `
    -SupervisorScript $SupervisorScript `
    -ApplicationPath $ResolvedApplication `
    -ConfigurationPath $ConfigPath
$WScriptPath = Join-Path $env:SystemRoot "System32\wscript.exe"
$LauncherArguments = (
    "//B `"$ReceiverLauncher`""
)
try {
    $TaskAction = New-ScheduledTaskAction `
        -Execute $WScriptPath `
        -Argument $LauncherArguments `
        -WorkingDirectory (Split-Path -Parent $ResolvedApplication)
    $TaskTrigger = New-ScheduledTaskTrigger -AtLogOn -User $TargetUserSid
    $TaskPrincipal = New-ScheduledTaskPrincipal `
        -UserId $TargetUserSid `
        -LogonType Interactive `
        -RunLevel Limited
    $TaskSettings = New-ScheduledTaskSettingsSet `
        -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit ([TimeSpan]::Zero) `
        -MultipleInstances IgnoreNew `
        -RestartCount 999 `
        -RestartInterval (New-TimeSpan -Minutes 1) `
        -StartWhenAvailable
    $ReceiverTask = New-ScheduledTask `
        -Action $TaskAction `
        -Trigger $TaskTrigger `
        -Principal $TaskPrincipal `
        -Settings $TaskSettings `
        -Description "Mantem o receptor da impressora HEFE PDF em execucao."
    Register-ScheduledTask `
        -TaskName $ReceiverTaskName `
        -InputObject $ReceiverTask `
        -Force | Out-Null
    Start-ScheduledTask -TaskName $ReceiverTaskName
}
catch {
    Unregister-ScheduledTask `
        -TaskName $ReceiverTaskName `
        -Confirm:$false `
        -ErrorAction SilentlyContinue
    $Shell = New-Object -ComObject WScript.Shell
    $Shortcut = $Shell.CreateShortcut($StartupShortcut)
    $Shortcut.TargetPath = $WScriptPath
    $Shortcut.Arguments = $LauncherArguments
    $Shortcut.WorkingDirectory = Split-Path -Parent $ResolvedApplication
    $Shortcut.Description = "Supervisiona o receptor da impressora HEFE PDF"
    $Shortcut.Save()
}

Write-Host "Fila '$PrinterName' configurada com sucesso." -ForegroundColor Green
