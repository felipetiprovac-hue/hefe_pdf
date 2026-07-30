from __future__ import annotations

import os
import secrets
import tempfile
import time
from pathlib import Path

from hefe_pdf.config import (
    APP_EXECUTABLE_NAME,
    PREVIEW_FILE_PREFIX,
    PRINT_JOB_FILE_PREFIX,
    PRIVATE_TEMP_MAX_AGE_SECONDS,
    VIRTUAL_PRINTER_CONFIG_FILE,
    VIRTUAL_PRINTER_RECEIVER_LOCK_FILE,
)


def app_data_directory() -> Path:
    root = os.environ.get("LOCALAPPDATA")
    base = Path(root) if root else Path.home() / "AppData" / "Local"
    return base / APP_EXECUTABLE_NAME


def log_directory() -> Path:
    return app_data_directory() / "logs"


def private_temp_directory() -> Path:
    return Path(tempfile.gettempdir()) / APP_EXECUTABLE_NAME


def prepare_private_temp_directory() -> Path:
    directory = private_temp_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory


def printer_capture_directory() -> Path:
    return private_temp_directory() / "printer-capture"


def prepare_printer_capture_directory() -> Path:
    directory = printer_capture_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory


def new_preview_path() -> Path:
    directory = prepare_private_temp_directory()
    return directory / f"{PREVIEW_FILE_PREFIX}{secrets.token_hex(16)}.pdf"


def new_print_job_path() -> Path:
    directory = prepare_private_temp_directory()
    return directory / f"{PRINT_JOB_FILE_PREFIX}{secrets.token_hex(16)}.pdf"


def virtual_printer_config_path() -> Path:
    return app_data_directory() / VIRTUAL_PRINTER_CONFIG_FILE


def virtual_printer_receiver_lock_path() -> Path:
    return private_temp_directory() / VIRTUAL_PRINTER_RECEIVER_LOCK_FILE


def remove_private_temp_file(path: Path) -> bool:
    candidate = Path(path)
    directory = private_temp_directory()
    try:
        if candidate.parent.resolve() != directory.resolve():
            return False
        if not candidate.name.startswith(PREVIEW_FILE_PREFIX):
            return False
        candidate.unlink(missing_ok=True)
    except OSError:
        return False
    return True


def remove_print_job_file(path: Path) -> bool:
    candidate = Path(path)
    directory = private_temp_directory()
    try:
        if candidate.parent.resolve() != directory.resolve():
            return False
        if not candidate.name.startswith(PRINT_JOB_FILE_PREFIX) or candidate.suffix != ".pdf":
            return False
        candidate.unlink(missing_ok=True)
    except OSError:
        return False
    return True


def cleanup_stale_private_temp_files(
    *,
    max_age_seconds: int = PRIVATE_TEMP_MAX_AGE_SECONDS,
) -> int:
    directory = private_temp_directory()
    if not directory.exists():
        return 0

    cutoff = time.time() - max(0, max_age_seconds)
    removed = 0
    try:
        children = list(directory.iterdir())
    except OSError:
        return 0

    for child in children:
        if not child.name.startswith((PREVIEW_FILE_PREFIX, PRINT_JOB_FILE_PREFIX)):
            continue
        try:
            if not (child.is_file() or child.is_symlink()):
                continue
            if child.stat().st_mtime > cutoff:
                continue
            child.unlink(missing_ok=True)
        except OSError:
            continue
        removed += 1
    return removed
