from __future__ import annotations

import os
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader

from hefe_pdf.models.visual_element import (
    FreehandElement,
    ImageElement,
    ShapeElement,
    TextBoxElement,
)
from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_document_service import PdfDocumentService
from hefe_pdf.services.pdf_page_service import PdfPageService
from hefe_pdf.utils.atomic_file import TEMP_PREFIX


def test_write_pages_applies_order_rotation_and_deletion(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "editado.pdf"

    result = PdfPageService().write_pages(
        sample_pdf,
        destination,
        [2, 0],
        {2: 90},
    )

    reader = PdfReader(result)
    assert len(reader.pages) == 2
    assert "3" in (reader.pages[0].extract_text() or "")
    assert "1" in (reader.pages[1].extract_text() or "")
    assert reader.pages[0].rotation == 90
    assert reader.metadata.title == "Documento sintético"


def test_write_pages_combines_existing_and_session_rotation(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    first_output = tmp_path / "primeiro.pdf"
    second_output = tmp_path / "segundo.pdf"
    service = PdfPageService()
    service.write_pages(sample_pdf, first_output, [0], {0: 90})

    service.write_pages(first_output, second_output, [0], {0: 270})

    assert PdfReader(second_output).pages[0].rotation == 0


def test_write_pages_extracts_subset_without_changing_source(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    original = sample_pdf.read_bytes()
    destination = tmp_path / "extraidas.pdf"

    PdfPageService().write_pages(
        sample_pdf,
        destination,
        [0, 2],
        {2: 180},
        operation="extract",
    )

    reader = PdfReader(destination)
    assert len(reader.pages) == 2
    assert reader.pages[1].rotation == 180
    assert sample_pdf.read_bytes() == original


def test_write_pages_applies_text_boxes(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "com-texto.pdf"

    PdfPageService().write_pages(
        sample_pdf,
        destination,
        [0, 1, 2],
        {},
        text_boxes=(
            TextBoxElement(
                element_id="texto-1",
                source_page=1,
                text="APROVADO PELO HEFE",
                x=0.12,
                y=0.42,
                width=0.76,
                height=0.18,
                font_size=16,
            ),
        ),
    )

    reader = PdfReader(destination)
    assert "APROVADO PELO HEFE" not in (reader.pages[0].extract_text() or "")
    assert "APROVADO PELO HEFE" in (reader.pages[1].extract_text() or "")


def test_text_wrap_splits_long_words_to_fit_narrow_boxes() -> None:
    lines = PdfPageService._wrap_text("TesteHEFEPDF", width=22, font_size=10)

    assert "".join(lines) == "TesteHEFEPDF"
    assert all(len(line) <= 4 for line in lines)


def test_write_pages_applies_visual_layers(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "camadas-visuais.pdf"
    image = tmp_path / "assinatura.png"
    Image.new("RGBA", (80, 30), (0, 70, 140, 255)).save(image)

    PdfPageService().write_pages(
        sample_pdf,
        destination,
        [0, 1, 2],
        {},
        images=(
            ImageElement(
                element_id="img-1",
                source_page=0,
                path=image,
                x=0.18,
                y=0.2,
                width=0.25,
                height=0.08,
                kind="signature",
            ),
        ),
        shapes=(
            ShapeElement(
                element_id="shape-1",
                source_page=0,
                kind="highlight",
                x=0.1,
                y=0.35,
                width=0.4,
                height=0.08,
            ),
            ShapeElement(
                element_id="shape-2",
                source_page=0,
                kind="line",
                x=0.2,
                y=0.5,
                width=0.3,
                height=0.1,
            ),
        ),
        freehand=(
            FreehandElement(
                element_id="free-1",
                source_page=0,
                points=((0.2, 0.7), (0.24, 0.73), (0.3, 0.68)),
            ),
        ),
    )

    reader = PdfReader(destination)
    assert len(reader.pages) == 3


def test_write_pages_never_overwrites_source(sample_pdf: Path) -> None:
    original = sample_pdf.read_bytes()

    with pytest.raises(PdfOperationError) as error:
        PdfPageService().write_pages(sample_pdf, sample_pdf, [0], {})

    assert error.value.code == PdfErrorCode.ORIGINAL_OVERWRITE
    assert sample_pdf.read_bytes() == original


def test_write_pages_requires_explicit_replace(
    sample_pdf: Path,
    single_page_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "existente.pdf"
    destination.write_bytes(single_page_pdf.read_bytes())
    existing = destination.read_bytes()

    with pytest.raises(PdfOperationError) as error:
        PdfPageService().write_pages(sample_pdf, destination, [0, 1], {})

    assert error.value.code == PdfErrorCode.DESTINATION_EXISTS
    assert destination.read_bytes() == existing


def test_write_pages_cleans_temporary_after_invalid_page(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "invalido.pdf"

    with pytest.raises(PdfOperationError) as error:
        PdfPageService().write_pages(sample_pdf, destination, [99], {})

    assert error.value.code == PdfErrorCode.INVALID_PDF
    assert not destination.exists()
    assert not list(tmp_path.glob(f"{TEMP_PREFIX}*"))


def test_write_pages_rejects_empty_output(sample_pdf: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        PdfPageService().write_pages(sample_pdf, tmp_path / "vazio.pdf", [], {})


def test_write_pages_rejects_duplicate_pages(sample_pdf: Path, tmp_path: Path) -> None:
    destination = tmp_path / "duplicado.pdf"

    with pytest.raises(ValueError):
        PdfPageService().write_pages(sample_pdf, destination, [0, 0], {})

    assert not destination.exists()


def test_write_pages_rejects_hard_link_to_source(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    alias = tmp_path / "atalho-fisico.pdf"
    try:
        os.link(sample_pdf, alias)
    except OSError as error:
        pytest.skip(f"Hard links não estão disponíveis neste volume: {error}")
    original = sample_pdf.read_bytes()

    with pytest.raises(PdfOperationError) as captured:
        PdfPageService().write_pages(
            sample_pdf,
            alias,
            [0],
            {},
            allow_replace=True,
        )

    assert captured.value.code == PdfErrorCode.ORIGINAL_OVERWRITE
    assert sample_pdf.read_bytes() == original


def test_failed_validation_preserves_existing_destination(
    sample_pdf: Path,
    single_page_pdf: Path,
    tmp_path: Path,
) -> None:
    class RejectingDocumentService(PdfDocumentService):
        def inspect(self, path: str | Path) -> object:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=Path(path).name,
                operation="save",
            )

    destination = tmp_path / "destino-existente.pdf"
    destination.write_bytes(single_page_pdf.read_bytes())
    existing = destination.read_bytes()

    with pytest.raises(PdfOperationError):
        PdfPageService(RejectingDocumentService()).write_pages(
            sample_pdf,
            destination,
            [0, 1],
            {},
            allow_replace=True,
        )

    assert destination.read_bytes() == existing
    assert not list(tmp_path.glob(f"{TEMP_PREFIX}*"))
