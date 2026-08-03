from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "script_name",
    [
        "build_installer.ps1",
        "install_virtual_printer.ps1",
        "run_virtual_printer_receiver.ps1",
        "uninstall_virtual_printer.ps1",
    ],
)
def test_virtual_printer_script_has_valid_powershell_syntax(script_name: str) -> None:
    project_root = Path(__file__).resolve().parents[2]
    script = project_root / "scripts" / script_name
    source = script.read_text(encoding="utf-8")
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if powershell is None:
        pytest.skip("PowerShell não está disponível neste ambiente.")
    quoted_script = str(script).replace("'", "''")
    parse_command = (
        f"$ScriptPath = '{quoted_script}'; "
        "$tokens = $null; $errors = $null; "
        "[Management.Automation.Language.Parser]::ParseFile("
        "$ScriptPath, [ref]$tokens, [ref]$errors) | Out-Null; "
        "if ($errors.Count -gt 0) { $errors | Out-String | Write-Error }"
    )

    assert "[CmdletBinding()]" in source
    assert "HEFE PDF" in source or "HefePDF" in source
    if script_name == "install_virtual_printer.ps1":
        assert "$MinimumWindowsBuild = 22000" in source
        assert "Microsoft Print To PDF" in source
        assert "Add-PrinterPort" in source
        assert "Add-Printer `" in source
        assert '$PortName = "\\\\.\\pipe\\HefePdfVirtualPrinter"' in source
        assert 'transport = "named_pipe"' in source
        assert "Register-ScheduledTask" in source
        assert "Start-ScheduledTask" in source
        assert "run_virtual_printer_receiver.ps1" in source
        assert "HEFE PDF - Receptor.vbs" in source
        assert "wscript.exe" in source
        assert "Shell.Run(Command, 0, True)" in source
    if script_name == "run_virtual_printer_receiver.ps1":
        assert 'ArgumentList "--print-receiver"' in source
        assert '"--wait-for-receiver-lock"' in source
        assert "$Receiver.WaitForExit()" in source
        assert "RestartDelayMilliseconds = 500" in source
        assert "$SupervisorLockPath" in source
        assert "Get-RunningReceiver" in source
    if script_name == "uninstall_virtual_printer.ps1":
        assert "Stop-ScheduledTask" in source
        assert "Unregister-ScheduledTask" in source
        assert "HEFE PDF - Receptor.vbs" in source
    if script_name == "build_installer.ps1":
        assert "Test-ProjectBuildCurrent" in source
        assert "install_virtual_printer.ps1" in source
        assert "run_virtual_printer_receiver.ps1" in source
        assert "uninstall_virtual_printer.ps1" in source
    subprocess.run(
        [
            powershell,
            "-NoProfile",
            "-Command",
            parse_command,
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_inno_installer_installs_application_and_virtual_printer() -> None:
    project_root = Path(__file__).resolve().parents[2]
    installer = project_root / "installer" / "HefePDF.iss"
    source = installer.read_text(encoding="utf-8")

    assert "PrivilegesRequired=admin" in source
    assert "DefaultDirName={autopf}\\HEFE PDF" in source
    assert 'Source: "{#SourceDir}\\*"' in source
    assert "install_virtual_printer.ps1" in source
    assert "uninstall_virtual_printer.ps1" in source
    assert "MinimumApplicationBuild = 22000" in source
    assert "MinimumVirtualPrinterBuild" not in source
    assert "HasDotNet8Runtime" not in source
    assert "PrintSupportPackagePath" not in source
    assert "checkedonce" not in source
    assert "ShouldInstallVirtualPrinter" in source
    assert "HasExistingVirtualPrinter" in source
    assert "Tasks: virtualprinter" not in source
