from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

TEMP_PREFIX = ".hefe-pdf-"


def paths_refer_to_same_file(first: Path, second: Path) -> bool:
    first_normalized = os.path.normcase(os.path.abspath(first))
    second_normalized = os.path.normcase(os.path.abspath(second))
    if first_normalized == second_normalized:
        return True

    try:
        return first.exists() and second.exists() and os.path.samefile(first, second)
    except OSError:
        return False


@contextmanager
def temporary_sibling(destination: Path) -> Iterator[Path]:
    """Yield a private temporary PDF beside destination and always clean leftovers."""

    destination = Path(destination)
    with tempfile.NamedTemporaryFile(
        mode="wb",
        prefix=TEMP_PREFIX,
        suffix=".pdf",
        dir=destination.parent,
        delete=False,
    ) as handle:
        temporary_path = Path(handle.name)

    try:
        yield temporary_path
    finally:
        if temporary_path.parent == destination.parent and temporary_path.name.startswith(
            TEMP_PREFIX
        ):
            temporary_path.unlink(missing_ok=True)


def publish_atomic(
    temporary_path: Path,
    destination: Path,
    *,
    allow_replace: bool,
) -> None:
    """Publish a completed sibling file atomically on the supported Windows platform."""

    if allow_replace:
        os.replace(temporary_path, destination)
    else:
        # On Windows, os.rename is atomic and refuses an existing destination.
        # This closes the race between the earlier existence check and publication.
        os.rename(temporary_path, destination)
