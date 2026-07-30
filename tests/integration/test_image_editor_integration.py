from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from pypdf import PdfReader

from hefe_pdf.models.visual_element import ImageElement
from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_conversion_service import PdfConversionService
from hefe_pdf.services.pdf_page_service import PdfPageService


def test_editor_image_inspection_decodes_png_and_jpeg(tmp_path: Path) -> None:
    png = tmp_path / "transparente.png"
    jpeg = tmp_path / "foto.jpg"
    Image.new("RGBA", (160, 40), (20, 80, 160, 90)).save(png)
    Image.new("RGB", (45, 90), (240, 240, 240)).save(jpeg)

    service = PdfConversionService()

    assert service.inspect_editor_image(png) == (160, 40)
    assert service.inspect_editor_image(jpeg) == (45, 90)


def test_editor_image_inspection_rejects_corrupt_image(tmp_path: Path) -> None:
    corrupt = tmp_path / "corrompida.png"
    corrupt.write_bytes(b"nao-e-uma-imagem")

    with pytest.raises(PdfOperationError) as error:
        PdfConversionService().inspect_editor_image(corrupt)

    assert error.value.code == PdfErrorCode.UNSUPPORTED_MEDIA
    assert error.value.file_name == corrupt.name


def test_write_pages_preserves_png_transparency(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    image = tmp_path / "marca-transparente.png"
    transparent = Image.new("RGBA", (120, 60), (0, 0, 0, 0))
    drawing = ImageDraw.Draw(transparent)
    drawing.rectangle((12, 12, 108, 48), fill=(20, 90, 180, 150))
    transparent.save(image)
    destination = tmp_path / "com-transparencia.pdf"

    PdfPageService().write_pages(
        sample_pdf,
        destination,
        [0, 1, 2],
        {},
        images=(
            ImageElement(
                element_id="img-alpha",
                source_page=0,
                path=image,
                x=0.2,
                y=0.2,
                width=0.4,
                height=0.1,
                aspect_ratio=2.0,
            ),
        ),
    )

    resources = PdfReader(destination).pages[0]["/Resources"]["/XObject"].get_object()
    image_objects = [
        reference.get_object()
        for reference in resources.values()
        if reference.get_object().get("/Subtype") == "/Image"
    ]
    assert image_objects
    assert any("/SMask" in image_object for image_object in image_objects)


@pytest.mark.parametrize(
    ("file_name", "content", "expected_code"),
    [
        ("removida.png", None, PdfErrorCode.FILE_NOT_FOUND),
        ("corrompida.png", b"conteudo-invalido", PdfErrorCode.UNSUPPORTED_MEDIA),
    ],
)
def test_write_pages_rejects_unavailable_editor_image_without_publishing(
    sample_pdf: Path,
    tmp_path: Path,
    file_name: str,
    content: bytes | None,
    expected_code: PdfErrorCode,
) -> None:
    image = tmp_path / file_name
    if content is not None:
        image.write_bytes(content)
    destination = tmp_path / "nao-publicado.pdf"

    with pytest.raises(PdfOperationError) as error:
        PdfPageService().write_pages(
            sample_pdf,
            destination,
            [0, 1, 2],
            {},
            images=(
                ImageElement(
                    element_id="img-invalida",
                    source_page=0,
                    path=image,
                    x=0.2,
                    y=0.2,
                    width=0.3,
                    height=0.1,
                    aspect_ratio=3.0,
                ),
            ),
        )

    assert error.value.code == expected_code
    assert not destination.exists()
