[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ApplicationPath,

    [Parameter(Mandatory = $true)]
    [string]$ConfigurationPath,

    [Parameter(Mandatory = $false)]
    [ValidateRange(100, 60000)]
    [int]$RestartDelayMilliseconds = 500
)

$ErrorActionPreference = "Stop"

$ResolvedApplication = (Resolve-Path -LiteralPath $ApplicationPath -ErrorAction Stop).Path
if ([IO.Path]::GetFileName($ResolvedApplication) -ine "HefePDF.exe") {
    throw "O aplicativo informado deve ser o executavel HefePDF.exe."
}

function Get-RunningReceiver {
    return Get-CimInstance Win32_Process -Filter "Name='HefePDF.exe'" `
        -ErrorAction SilentlyContinue |
        Where-Object {
            $_.ExecutablePath -eq $ResolvedApplication -and
            $_.CommandLine -like "*--print-receiver*"
        } |
        Select-Object -First 1
}

$WorkingDirectory = Split-Path -Parent $ResolvedApplication
$SupervisorLockPath = "$ConfigurationPath.supervisor.lock"
try {
    $SupervisorLock = [IO.File]::Open(
        $SupervisorLockPath,
        [IO.FileMode]::OpenOrCreate,
        [IO.FileAccess]::ReadWrite,
        [IO.FileShare]::None
    )
}
catch {
    return
}

try {
    while (Test-Path -LiteralPath $ConfigurationPath -PathType Leaf) {
        $ExistingReceiver = Get-RunningReceiver
        if ($ExistingReceiver) {
            Wait-Process `
                -Id $ExistingReceiver.ProcessId `
                -ErrorAction SilentlyContinue
            continue
        }

        try {
            $Receiver = Start-Process `
                -FilePath $ResolvedApplication `
                -ArgumentList "--print-receiver", "--wait-for-receiver-lock" `
                -WorkingDirectory $WorkingDirectory `
                -WindowStyle Hidden `
                -PassThru
            $Receiver.WaitForExit()
        }
        catch {
            # A tarefa continua supervisionando falhas transitorias de inicializacao.
        }

        if (-not (Test-Path -LiteralPath $ConfigurationPath -PathType Leaf)) {
            break
        }
        Start-Sleep -Milliseconds $RestartDelayMilliseconds
    }
}
finally {
    $SupervisorLock.Dispose()
    Remove-Item `
        -LiteralPath $SupervisorLockPath `
        -Force `
        -ErrorAction SilentlyContinue
}
