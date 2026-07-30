from __future__ import annotations

from pathlib import Path

import pytest

from hefe_pdf.models.document_session import DocumentSession


def test_annotations_normalize_color_stroke_and_participate_in_history(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=1)

    assert session.add_shape_element(
        logical_page=0,
        kind="rectangle",
        x=0.1,
        y=0.2,
        width=0.3,
        height=0.2,
        color="#eb5757",
        stroke_width=40,
        filled=True,
    )
    shape_id = session.shapes[0].element_id

    assert session.shapes[0].color == "#EB5757"
    assert session.shapes[0].stroke_width == 24.0
    assert session.shapes[0].filled
    assert session.update_annotation_element(
        shape_id,
        color="#27ae60",
        stroke_width=6.5,
        filled=False,
    )
    assert session.shapes[0].color == "#27AE60"
    assert session.shapes[0].stroke_width == 6.5
    assert not session.shapes[0].filled
    assert session.undo()
    assert session.shapes[0].color == "#EB5757"
    assert session.shapes[0].filled
    assert session.redo()
    assert session.shapes[0].color == "#27AE60"
    assert not session.shapes[0].filled


@pytest.mark.parametrize(
    "shape_kind",
    ["rectangle", "ellipse", "triangle", "diamond", "line", "arrow", "highlight"],
)
def test_geometric_shape_kinds_can_be_added(tmp_path: Path, shape_kind: str) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=1)

    assert session.add_shape_element(
        logical_page=0,
        kind=shape_kind,
        x=0.1,
        y=0.2,
        width=0.3,
        height=0.2,
    )

    assert session.shapes[0].kind == shape_kind


def test_freehand_style_can_be_updated_without_changing_points(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=1)
    points = ((0.1, 0.1), (0.2, 0.25), (0.4, 0.2))
    assert session.add_freehand_element(
        logical_page=0,
        points=points,
        color="#2f80ed",
        stroke_width=2,
    )

    element_id = session.freehand[0].element_id
    assert session.update_annotation_element(
        element_id,
        color="#F2C94C",
        stroke_width=8,
    )

    assert session.freehand[0].points == points
    assert session.freehand[0].color == "#F2C94C"
    assert session.freehand[0].stroke_width == 8


@pytest.mark.parametrize(
    ("kind", "color", "stroke_width"),
    [
        ("shape", "vermelho", 2.0),
        ("shape", "#12345G", 2.0),
        ("shape", "#123456", float("nan")),
        ("freehand", "azul", 2.0),
        ("freehand", "#123456", float("inf")),
    ],
)
def test_annotations_reject_invalid_style_without_history(
    tmp_path: Path,
    kind: str,
    color: str,
    stroke_width: float,
) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=1)

    with pytest.raises(ValueError):
        if kind == "shape":
            session.add_shape_element(
                logical_page=0,
                kind="line",
                x=0.1,
                y=0.1,
                width=0.3,
                height=0.1,
                color=color,
                stroke_width=stroke_width,
            )
        else:
            session.add_freehand_element(
                logical_page=0,
                points=((0.1, 0.1), (0.2, 0.2)),
                color=color,
                stroke_width=stroke_width,
            )

    assert not session.shapes
    assert not session.freehand
    assert not session.undo_stack


def test_freehand_rejects_non_finite_points(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=1)

    with pytest.raises(ValueError, match="pontos"):
        session.add_freehand_element(
            logical_page=0,
            points=((0.1, 0.1), (float("nan"), 0.2)),
        )

    assert not session.freehand
