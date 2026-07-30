from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader

from hefe_pdf.services.pdf_export_service import PdfExportService


def test_page_number_style_is_written_to_selected_page(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "numerado_estilo.pdf"

    result = PdfExportService().add_page_numbers(
        sample_pdf,
        destination,
        page_numbers=(0,),
        font_size=18,
        color="#FF0000",
        opacity=0.5,
    )

    reader = PdfReader(result)
    content = reader.pages[0].get_contents().get_data()
    assert b"18 Tf" in content
    assert b"1 0 0 rg" in content
    assert "1" in (reader.pages[0].extract_text() or "")
    assert sample_pdf.exists()


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"font_size": 5}, "tamanho"),
        ({"color": "vermelho"}, "cor"),
        ({"opacity": 0.05}, "opacidade"),
    ],
)
def test_page_number_style_rejects_invalid_values(
    sample_pdf: Path,
    tmp_path: Path,
    options: dict[str, object],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        PdfExportService().add_page_numbers(
            sample_pdf,
            tmp_path / "invalido.pdf",
            **options,
        )
