from __future__ import annotations

import os
from pathlib import Path

import pytest

from hefe_pdf.utils.atomic_file import (
    TEMP_PREFIX,
    paths_refer_to_same_file,
    publish_atomic,
    temporary_sibling,
)


def test_temporary_sibling_is_private_and_cleaned(tmp_path: Path) -> None:
    destination = tmp_path / "destino.pdf"

    with temporary_sibling(destination) as temporary:
        assert temporary.parent == destination.parent
        assert temporary.name.startswith(TEMP_PREFIX)
        assert temporary.exists()
        temporary.write_bytes(b"temporario")

    assert not temporary.exists()


def test_paths_detect_same_normalized_path(tmp_path: Path) -> None:
    source = tmp_path / "entrada.pdf"
    source.write_bytes(b"pdf")

    assert paths_refer_to_same_file(source, source.parent / "." / source.name)


def test_paths_detect_hard_link_to_original(tmp_path: Path) -> None:
    source = tmp_path / "entrada.pdf"
    alias = tmp_path / "atalho.pdf"
    source.write_bytes(b"pdf")
    try:
        os.link(source, alias)
    except OSError as error:
        pytest.skip(f"Sistema de arquivos sem suporte a hard link: {error}")

    assert paths_refer_to_same_file(source, alias)


def test_publish_without_replace_refuses_existing_destination(tmp_path: Path) -> None:
    temporary = tmp_path / "temporario.pdf"
    destination = tmp_path / "destino.pdf"
    temporary.write_bytes(b"novo")
    destination.write_bytes(b"existente")

    with pytest.raises(FileExistsError):
        publish_atomic(temporary, destination, allow_replace=False)

    assert destination.read_bytes() == b"existente"
    assert temporary.exists()


def test_publish_with_replace_is_atomic(tmp_path: Path) -> None:
    temporary = tmp_path / "temporario.pdf"
    destination = tmp_path / "destino.pdf"
    temporary.write_bytes(b"novo")
    destination.write_bytes(b"antigo")

    publish_atomic(temporary, destination, allow_replace=True)

    assert destination.read_bytes() == b"novo"
    assert not temporary.exists()
