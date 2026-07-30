from __future__ import annotations

from pathlib import Path

import pytest

from hefe_pdf.models.document_session import DocumentSession


def test_image_aspect_ratio_is_stored_in_history(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=1)

    assert session.add_image_element(
        logical_page=0,
        path=tmp_path / "foto.png",
        x=0.2,
        y=0.2,
        width=0.3,
        height=0.1,
        aspect_ratio=3.0,
    )

    assert session.images[0].aspect_ratio == 3.0
    assert session.undo()
    assert not session.images
    assert session.redo()
    assert session.images[0].aspect_ratio == 3.0


@pytest.mark.parametrize("aspect_ratio", [0.0, -1.0, float("inf"), float("nan")])
def test_image_aspect_ratio_must_be_positive_and_finite(
    tmp_path: Path,
    aspect_ratio: float,
) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=1)

    with pytest.raises(ValueError, match="proporcao"):
        session.add_image_element(
            logical_page=0,
            path=tmp_path / "foto.png",
            x=0.2,
            y=0.2,
            width=0.3,
            height=0.1,
            aspect_ratio=aspect_ratio,
        )

    assert not session.images
    assert not session.undo_stack
