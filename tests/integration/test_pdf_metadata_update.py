from pathlib import Path

import pytest
from pypdf import PdfReader

from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_document_service import PdfDocumentService


def test_update_metadata_preserves_pages_source_and_unedited_fields(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    original = sample_pdf.read_bytes()
    destination = tmp_path / "metadados atualizados.pdf"

    result = PdfDocumentService().update_metadata(
        sample_pdf,
        destination,
        expected_page_count=3,
        title="Relatório final",
        author="Equipe Financeira",
        subject="Fechamento mensal",
        keywords="financeiro, interno",
    )

    reader = PdfReader(result)
    assert len(reader.pages) == 3
    assert reader.metadata.title == "Relatório final"
    assert reader.metadata.author == "Equipe Financeira"
    assert reader.metadata.subject == "Fechamento mensal"
    assert reader.metadata.keywords == "financeiro, interno"
    assert reader.metadata.creator
    assert sample_pdf.read_bytes() == original


def test_update_metadata_never_overwrites_source(sample_pdf: Path) -> None:
    original = sample_pdf.read_bytes()

    with pytest.raises(PdfOperationError) as captured:
        PdfDocumentService().update_metadata(
            sample_pdf,
            sample_pdf,
            expected_page_count=3,
            title="Não aplicar",
            author="",
            subject="",
            keywords="",
            allow_replace=True,
        )

    assert captured.value.code == PdfErrorCode.ORIGINAL_OVERWRITE
    assert sample_pdf.read_bytes() == original
