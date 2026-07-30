from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest


def _powershell() -> str:
    executable = shutil.which("powershell.exe") or shutil.which("powershell")
    if executable is None:
        pytest.skip("PowerShell não está disponível neste ambiente.")
    return executable


def _run_build_state(script: Path, command: str) -> str:
    result = subprocess.run(
        [
            _powershell(),
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            f". '{script}'; {command}",
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.stdout.strip()


def test_build_fingerprint_detects_source_changes(tmp_path: Path) -> None:
    project = tmp_path / "projeto"
    distribution = project / "dist" / "HefePDF"
    source = project / "src" / "hefe_pdf"
    scripts = project / "scripts"
    source.mkdir(parents=True)
    scripts.mkdir()
    distribution.mkdir(parents=True)
    (source / "app.py").write_text("VERSION = 1\n", encoding="utf-8")
    (scripts / "launcher.py").write_text("print('ok')\n", encoding="utf-8")
    (distribution / "HefePDF.exe").write_bytes(b"synthetic executable")

    build_state = (Path(__file__).resolve().parents[2] / "scripts" / "build_state.ps1").resolve()
    quoted_project = str(project).replace("'", "''")
    quoted_distribution = str(distribution).replace("'", "''")
    write_command = (
        f"Write-ProjectBuildFingerprint -ProjectRoot '{quoted_project}' "
        f"-Distribution '{quoted_distribution}'"
    )
    test_command = (
        f"Test-ProjectBuildCurrent -ProjectRoot '{quoted_project}' "
        f"-Distribution '{quoted_distribution}'"
    )

    _run_build_state(build_state, write_command)

    assert _run_build_state(build_state, test_command) == "True"

    (source / "app.py").write_text("VERSION = 2\n", encoding="utf-8")

    assert _run_build_state(build_state, test_command) == "False"


def test_build_fingerprint_ignores_python_cache_files(tmp_path: Path) -> None:
    project = tmp_path / "projeto"
    distribution = project / "dist" / "HefePDF"
    cache = project / "src" / "hefe_pdf" / "__pycache__"
    cache.mkdir(parents=True)
    distribution.mkdir(parents=True)
    (project / "src" / "hefe_pdf" / "app.py").write_text("VERSION = 1\n", encoding="utf-8")
    (distribution / "HefePDF.exe").write_bytes(b"synthetic executable")

    build_state = (Path(__file__).resolve().parents[2] / "scripts" / "build_state.ps1").resolve()
    quoted_project = str(project).replace("'", "''")
    quoted_distribution = str(distribution).replace("'", "''")
    write_command = (
        f"Write-ProjectBuildFingerprint -ProjectRoot '{quoted_project}' "
        f"-Distribution '{quoted_distribution}'"
    )
    test_command = (
        f"Test-ProjectBuildCurrent -ProjectRoot '{quoted_project}' "
        f"-Distribution '{quoted_distribution}'"
    )
    _run_build_state(build_state, write_command)

    (cache / "app.cpython-314.pyc").write_bytes(b"cache changed")

    assert _run_build_state(build_state, test_command) == "True"
