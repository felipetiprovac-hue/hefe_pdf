[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

function Get-ProjectRelativePath {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ProjectRoot,

        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    $ResolvedRoot = [System.IO.Path]::GetFullPath($ProjectRoot).TrimEnd(
        [System.IO.Path]::DirectorySeparatorChar,
        [System.IO.Path]::AltDirectorySeparatorChar
    )
    $ResolvedPath = [System.IO.Path]::GetFullPath($Path)
    $RootPrefix = "$ResolvedRoot$([System.IO.Path]::DirectorySeparatorChar)"
    if (-not $ResolvedPath.StartsWith(
        $RootPrefix,
        [System.StringComparison]::OrdinalIgnoreCase
    )) {
        throw "O arquivo de entrada do build está fora do projeto."
    }

    return $ResolvedPath.Substring($RootPrefix.Length).Replace("\", "/")
}

function Get-ProjectBuildInputFiles {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ProjectRoot
    )

    $ResolvedRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
    $Files = [System.Collections.Generic.List[System.IO.FileInfo]]::new()
    $SourceRoot = Join-Path $ResolvedRoot "src"

    if (Test-Path -LiteralPath $SourceRoot -PathType Container) {
        Get-ChildItem -LiteralPath $SourceRoot -Recurse -File |
            Where-Object {
                $_.Extension -ne ".pyc" -and
                $_.FullName -notmatch "[\\/]+__pycache__[\\/]+"
            } |
            ForEach-Object { $Files.Add($_) }
    }

    $RelativeInputs = @(
        "scripts\launcher.py"
        "scripts\build.ps1"
        "scripts\build_state.ps1"
        "scripts\install_virtual_printer.ps1"
        "scripts\uninstall_virtual_printer.ps1"
        "scripts\run_virtual_printer_receiver.ps1"
        "pyproject.toml"
        "requirements.lock"
        "requirements-dev.lock"
        "README.md"
        "THIRD_PARTY_NOTICES.md"
    )
    foreach ($RelativePath in $RelativeInputs) {
        $Candidate = Join-Path $ResolvedRoot $RelativePath
        if (Test-Path -LiteralPath $Candidate -PathType Leaf) {
            $Files.Add((Get-Item -LiteralPath $Candidate))
        }
    }

    return $Files |
        Sort-Object {
            Get-ProjectRelativePath `
                -ProjectRoot $ResolvedRoot `
                -Path $_.FullName
        } -Unique
}

function Get-ProjectBuildFingerprint {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ProjectRoot
    )

    $ResolvedRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
    $Lines = foreach ($File in Get-ProjectBuildInputFiles -ProjectRoot $ResolvedRoot) {
        $RelativePath = Get-ProjectRelativePath `
            -ProjectRoot $ResolvedRoot `
            -Path $File.FullName
        $FileHash = (Get-FileHash -LiteralPath $File.FullName -Algorithm SHA256).Hash
        "$RelativePath`:$FileHash"
    }

    $Payload = [System.Text.Encoding]::UTF8.GetBytes(($Lines -join "`n"))
    $Hasher = [System.Security.Cryptography.SHA256]::Create()
    try {
        $Digest = $Hasher.ComputeHash($Payload)
    }
    finally {
        $Hasher.Dispose()
    }
    return ([System.BitConverter]::ToString($Digest)).Replace("-", "")
}

function Write-ProjectBuildFingerprint {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ProjectRoot,

        [Parameter(Mandatory = $true)]
        [string]$Distribution
    )

    $ResolvedDistribution = (Resolve-Path -LiteralPath $Distribution).Path
    $Fingerprint = Get-ProjectBuildFingerprint -ProjectRoot $ProjectRoot
    $Manifest = Join-Path $ResolvedDistribution ".build-fingerprint"
    $Temporary = Join-Path $ResolvedDistribution ".build-fingerprint.tmp"
    $Utf8WithoutBom = [System.Text.UTF8Encoding]::new($false)
    [System.IO.File]::WriteAllText($Temporary, "$Fingerprint`n", $Utf8WithoutBom)
    Move-Item -LiteralPath $Temporary -Destination $Manifest -Force
}

function Test-ProjectBuildCurrent {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ProjectRoot,

        [Parameter(Mandatory = $true)]
        [string]$Distribution
    )

    $Executable = Join-Path $Distribution "HefePDF.exe"
    $Manifest = Join-Path $Distribution ".build-fingerprint"
    if (
        -not (Test-Path -LiteralPath $Executable -PathType Leaf) -or
        -not (Test-Path -LiteralPath $Manifest -PathType Leaf)
    ) {
        return $false
    }

    $Stored = (Get-Content -LiteralPath $Manifest -Raw -Encoding UTF8).Trim()
    if (-not $Stored) {
        return $false
    }
    $Current = Get-ProjectBuildFingerprint -ProjectRoot $ProjectRoot
    return $Stored -eq $Current
}
