from __future__ import annotations

import os
import time
from pathlib import Path

import hefe_pdf.utils.paths as paths_module
from hefe_pdf.config import PREVIEW_FILE_PREFIX, PRINT_JOB_FILE_PREFIX
from hefe_pdf.utils.paths import (
    cleanup_stale_private_temp_files,
    new_preview_path,
    new_print_job_path,
    remove_print_job_file,
    remove_private_temp_file,
)


def test_preview_paths_are_private_and_unpredictable(
    monkeypatch,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    private_directory = tmp_path / "privado"
    monkeypatch.setattr(paths_module, "private_temp_directory", lambda: private_directory)

    first = new_preview_path()
    second = new_preview_path()

    assert first.parent == private_directory
    assert first.name.startswith(PREVIEW_FILE_PREFIX)
    assert first.suffix == ".pdf"
    assert first != second
    assert not first.exists()


def test_remove_private_temp_file_refuses_path_outside_managed_directory(
    monkeypatch,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    private_directory = tmp_path / "privado"
    private_directory.mkdir()
    outside = tmp_path / f"{PREVIEW_FILE_PREFIX}fora.pdf"
    outside.write_bytes(b"nao remover")
    monkeypatch.setattr(paths_module, "private_temp_directory", lambda: private_directory)

    assert not remove_private_temp_file(outside)
    assert outside.exists()


def test_print_job_paths_are_private_and_only_managed_jobs_are_removed(
    monkeypatch,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    private_directory = tmp_path / "privado"
    monkeypatch.setattr(paths_module, "private_temp_directory", lambda: private_directory)

    print_job = new_print_job_path()
    print_job.write_bytes(b"%PDF-1.4\n%%EOF")
    unrelated = private_directory / "documento.pdf"
    unrelated.write_bytes(b"preservar")

    assert print_job.name.startswith(PRINT_JOB_FILE_PREFIX)
    assert remove_print_job_file(print_job)
    assert not print_job.exists()
    assert not remove_print_job_file(unrelated)
    assert unrelated.exists()


def test_cleanup_removes_only_stale_managed_files(
    monkeypatch,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    private_directory = tmp_path / "privado"
    private_directory.mkdir()
    stale = private_directory / f"{PREVIEW_FILE_PREFIX}antigo.pdf"
    stale_print = private_directory / f"{PRINT_JOB_FILE_PREFIX}antigo.pdf"
    recent = private_directory / f"{PREVIEW_FILE_PREFIX}recente.pdf"
    unrelated = private_directory / "outro-arquivo.pdf"
    for path in (stale, stale_print, recent, unrelated):
        path.write_bytes(b"teste")
    old_time = time.time() - 10_000
    os.utime(stale, (old_time, old_time))
    os.utime(stale_print, (old_time, old_time))
    monkeypatch.setattr(paths_module, "private_temp_directory", lambda: private_directory)

    removed = cleanup_stale_private_temp_files(max_age_seconds=60)

    assert removed == 2
    assert not stale.exists()
    assert not stale_print.exists()
    assert recent.exists()
    assert unrelated.exists()
