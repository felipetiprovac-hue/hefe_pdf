from pathlib import Path

import pytest
from pypdf import PdfReader

from hefe_pdf.services.pdf_export_service import PdfExportService


def test_add_header_footer_applies_only_to_selected_pages_and_preserves_source(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    original = sample_pdf.read_bytes()
    destination = tmp_path / "com textos.pdf"

    result = PdfExportService().add_header_footer(
        sample_pdf,
        destination,
        header_text="Relatório mensal",
        footer_text="Uso interno",
        header_alignment="right",
        footer_alignment="left",
        page_numbers=(1,),
        font_name="Times-Roman",
        font_size=14,
        color="#336699",
    )

    texts = [page.extract_text() or "" for page in PdfReader(result).pages]
    assert "Relatório mensal" not in texts[0]
    assert "Uso interno" not in texts[0]
    assert "Relatório mensal" in texts[1]
    assert "Uso interno" in texts[1]
    assert "Relatório mensal" not in texts[2]
    assert "Uso interno" not in texts[2]
    assert sample_pdf.read_bytes() == original


@pytest.mark.parametrize(
    "options",
    [
        {"header_text": "", "footer_text": ""},
        {"header_text": "Topo", "header_alignment": "middle"},
        {"footer_text": "Base", "footer_alignment": "middle"},
        {"header_text": "Topo", "font_name": "Arial"},
        {"header_text": "Topo", "font_size": 5},
        {"header_text": "Topo", "color": "red"},
        {"header_text": "Topo", "page_numbers": ()},
        {"header_text": "Topo", "page_numbers": (0, 0)},
        {"header_text": "Topo", "page_numbers": (99,)},
    ],
)
def test_add_header_footer_rejects_invalid_configuration(
    options: dict[str, object],
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "não criar.pdf"

    with pytest.raises(ValueError):
        PdfExportService().add_header_footer(
            sample_pdf,
            destination,
            **options,
        )

    assert not destination.exists()
