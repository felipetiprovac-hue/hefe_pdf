from __future__ import annotations

import os
from pathlib import Path

import pytest
from pypdf import PdfReader

import hefe_pdf.services.pdf_document_service as service_module
from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_document_service import PdfDocumentService
from hefe_pdf.utils.atomic_file import TEMP_PREFIX


def assert_error_code(error: pytest.ExceptionInfo[PdfOperationError], code: PdfErrorCode) -> None:
    assert error.value.code == code


def test_inspect_returns_sanitized_metadata(sample_pdf: Path) -> None:
    metadata = PdfDocumentService().inspect(sample_pdf)

    assert metadata.path == sample_pdf
    assert metadata.page_count == 3
    assert metadata.title == "Documento sintético"


@pytest.mark.parametrize(
    ("fixture_name", "expected_code"),
    [
        ("corrupt_pdf", PdfErrorCode.INVALID_PDF),
        ("encrypted_pdf", PdfErrorCode.PASSWORD_REQUIRED),
    ],
)
def test_inspect_rejects_unusable_pdf(
    request: pytest.FixtureRequest,
    fixture_name: str,
    expected_code: PdfErrorCode,
) -> None:
    path = request.getfixturevalue(fixture_name)

    with pytest.raises(PdfOperationError) as error:
        PdfDocumentService().inspect(path)

    assert_error_code(error, expected_code)
    assert error.value.file_name == path.name
    assert error.value.operation == "open"


def test_inspect_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(PdfOperationError) as error:
        PdfDocumentService().inspect(tmp_path / "ausente.pdf")

    assert_error_code(error, PdfErrorCode.FILE_NOT_FOUND)


def test_inspect_rejects_non_pdf_extension(tmp_path: Path) -> None:
    path = tmp_path / "documento.txt"
    path.write_text("não é pdf", encoding="utf-8")

    with pytest.raises(PdfOperationError) as error:
        PdfDocumentService().inspect(path)

    assert_error_code(error, PdfErrorCode.UNSUPPORTED_EXTENSION)


def test_copy_as_creates_reopenable_pdf_without_changing_source(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    original = sample_pdf.read_bytes()
    destination = tmp_path / "cópia segura"

    result = PdfDocumentService().copy_as(sample_pdf, destination, expected_page_count=3)

    assert result == destination.with_suffix(".pdf")
    assert len(PdfReader(result).pages) == 3
    assert sample_pdf.read_bytes() == original
    assert not list(tmp_path.glob(f"{TEMP_PREFIX}*"))


def test_copy_as_never_overwrites_original(sample_pdf: Path) -> None:
    original = sample_pdf.read_bytes()

    with pytest.raises(PdfOperationError) as error:
        PdfDocumentService().copy_as(sample_pdf, sample_pdf, expected_page_count=3)

    assert_error_code(error, PdfErrorCode.ORIGINAL_OVERWRITE)
    assert sample_pdf.read_bytes() == original


def test_copy_as_rejects_hard_link_to_original(sample_pdf: Path, tmp_path: Path) -> None:
    alias = tmp_path / "alias.pdf"
    try:
        os.link(sample_pdf, alias)
    except OSError as error:
        pytest.skip(f"Sistema de arquivos sem suporte a hard link: {error}")

    with pytest.raises(PdfOperationError) as operation_error:
        PdfDocumentService().copy_as(sample_pdf, alias, expected_page_count=3)

    assert_error_code(operation_error, PdfErrorCode.ORIGINAL_OVERWRITE)


def test_copy_as_requires_confirmation_to_replace(
    sample_pdf: Path,
    single_page_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "existente.pdf"
    destination.write_bytes(single_page_pdf.read_bytes())
    existing = destination.read_bytes()

    with pytest.raises(PdfOperationError) as error:
        PdfDocumentService().copy_as(sample_pdf, destination, expected_page_count=3)

    assert_error_code(error, PdfErrorCode.DESTINATION_EXISTS)
    assert destination.read_bytes() == existing


def test_copy_as_replaces_only_when_explicitly_allowed(
    sample_pdf: Path,
    single_page_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "existente.pdf"
    destination.write_bytes(single_page_pdf.read_bytes())

    PdfDocumentService().copy_as(
        sample_pdf,
        destination,
        expected_page_count=3,
        allow_replace=True,
    )

    assert len(PdfReader(destination).pages) == 3


def test_copy_as_removes_temporary_when_validation_fails(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "saida.pdf"

    with pytest.raises(PdfOperationError) as error:
        PdfDocumentService().copy_as(sample_pdf, destination, expected_page_count=99)

    assert_error_code(error, PdfErrorCode.INVALID_PDF)
    assert not destination.exists()
    assert not list(tmp_path.glob(f"{TEMP_PREFIX}*"))


def test_copy_as_handles_destination_created_during_publication(
    monkeypatch: pytest.MonkeyPatch,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "concorrente.pdf"
    original_publish = service_module.publish_atomic

    def create_destination_then_publish(
        temporary_path: Path,
        destination_path: Path,
        *,
        allow_replace: bool,
    ) -> None:
        destination_path.write_bytes(b"criado por outro processo")
        original_publish(
            temporary_path,
            destination_path,
            allow_replace=allow_replace,
        )

    monkeypatch.setattr(service_module, "publish_atomic", create_destination_then_publish)

    with pytest.raises(PdfOperationError) as error:
        PdfDocumentService().copy_as(sample_pdf, destination, expected_page_count=3)

    assert_error_code(error, PdfErrorCode.DESTINATION_EXISTS)
    assert destination.read_bytes() == b"criado por outro processo"
    assert not list(tmp_path.glob(f"{TEMP_PREFIX}*"))
