from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from hefe_pdf.models.visual_element import FreehandElement, ShapeElement
from hefe_pdf.services.pdf_page_service import PdfPageService


def test_annotation_colors_strokes_and_highlight_opacity_are_materialized(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "marcacoes.pdf"

    PdfPageService().write_pages(
        sample_pdf,
        destination,
        [0, 1, 2],
        {},
        shapes=(
            ShapeElement(
                element_id="highlight-red",
                source_page=0,
                kind="highlight",
                x=0.1,
                y=0.2,
                width=0.4,
                height=0.08,
                color="#EB5757",
                stroke_width=5,
            ),
            ShapeElement(
                element_id="line-green",
                source_page=0,
                kind="line",
                x=0.2,
                y=0.4,
                width=0.3,
                height=0.1,
                color="#27AE60",
                stroke_width=7,
            ),
            ShapeElement(
                element_id="ellipse-blue",
                source_page=0,
                kind="ellipse",
                x=0.15,
                y=0.55,
                width=0.18,
                height=0.12,
                color="#2F80ED",
                stroke_width=4,
                filled=True,
            ),
            ShapeElement(
                element_id="triangle-blue",
                source_page=0,
                kind="triangle",
                x=0.38,
                y=0.55,
                width=0.18,
                height=0.12,
                color="#2F80ED",
                stroke_width=4,
            ),
            ShapeElement(
                element_id="diamond-blue",
                source_page=0,
                kind="diamond",
                x=0.61,
                y=0.55,
                width=0.18,
                height=0.12,
                color="#2F80ED",
                stroke_width=4,
            ),
            ShapeElement(
                element_id="arrow-blue",
                source_page=0,
                kind="arrow",
                x=0.2,
                y=0.62,
                width=0.32,
                height=0.1,
                color="#2F80ED",
                stroke_width=4,
            ),
        ),
        freehand=(
            FreehandElement(
                element_id="free-blue",
                source_page=0,
                points=((0.2, 0.7), (0.3, 0.75), (0.4, 0.68)),
                color="#2F80ED",
                stroke_width=9,
            ),
        ),
    )

    page = PdfReader(destination).pages[0]
    content = page.get_contents().get_data()
    resources = page["/Resources"].get_object()
    states = resources["/ExtGState"].get_object()

    assert b"0.921569 0.341176 0.341176 rg" in content
    assert b"0.184314 0.501961 0.929412 rg" in content
    assert b"0.152941 0.682353 0.376471 RG" in content
    assert b"0.184314 0.501961 0.929412 RG" in content
    assert b"7 w" in content
    assert b"9 w" in content
    assert any(float(state.get_object().get("/ca", 1)) == 0.35 for state in states.values())
