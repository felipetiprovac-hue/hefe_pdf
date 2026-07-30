from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QSize
from PySide6.QtPdf import QPdfDocument

from hefe_pdf.models.visual_element import ImageElement, ShapeElement
from hefe_pdf.services.pdf_page_service import PdfPageService


def _render_center(path: Path) -> tuple[int, int, int]:
    document = QPdfDocument()
    assert document.load(str(path)) == QPdfDocument.Error.None_
    page_size = document.pagePointSize(0)
    rendered = document.render(0, QSize(round(page_size.width()), round(page_size.height())))
    color = rendered.pixelColor(
        round(page_size.width() * 0.3),
        round(page_size.height() * 0.3),
    )
    document.close()
    return color.red(), color.green(), color.blue()


def test_pdf_materialization_respects_cross_type_layer_order(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "vermelho.png"
    Image.new("RGB", (100, 100), (255, 0, 0)).save(image_path)
    image = ImageElement(
        element_id="image-red",
        source_page=0,
        path=image_path,
        x=0.2,
        y=0.2,
        width=0.2,
        height=0.2,
    )
    highlight = ShapeElement(
        element_id="highlight-blue",
        source_page=0,
        kind="highlight",
        x=0.2,
        y=0.2,
        width=0.2,
        height=0.2,
        color="#2F80ED",
    )
    image_on_top = tmp_path / "imagem-no-topo.pdf"
    highlight_on_top = tmp_path / "destaque-no-topo.pdf"
    service = PdfPageService()

    service.write_pages(
        sample_pdf,
        image_on_top,
        [0, 1, 2],
        {},
        images=(image,),
        shapes=(highlight,),
        visual_order=(highlight.element_id, image.element_id),
    )
    service.write_pages(
        sample_pdf,
        highlight_on_top,
        [0, 1, 2],
        {},
        images=(image,),
        shapes=(highlight,),
        visual_order=(image.element_id, highlight.element_id),
    )

    red_top = _render_center(image_on_top)
    blue_top = _render_center(highlight_on_top)
    assert red_top[0] > red_top[2] + 100
    assert blue_top[2] > red_top[2] + 20
