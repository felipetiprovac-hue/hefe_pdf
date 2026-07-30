from __future__ import annotations

import os
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas

import hefe_pdf.services.pdf_export_service as service_module
from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_document_service import PdfDocumentService
from hefe_pdf.services.pdf_export_service import PdfExportService, parse_page_ranges
from hefe_pdf.utils.atomic_file import TEMP_PREFIX


def create_distinct_pdf(
    path: Path,
    widths: tuple[int, ...],
    *,
    title: str,
) -> Path:
    writer = PdfWriter()
    for width in widths:
        writer.add_blank_page(width=width, height=800)
    writer.add_metadata({"/Title": title})
    with path.open("wb") as stream:
        writer.write(stream)
    return path


def page_widths(path: Path) -> list[int]:
    return [round(float(page.mediabox.width)) for page in PdfReader(path).pages]


def temporary_files(directory: Path) -> list[Path]:
    return list(directory.glob(f"{TEMP_PREFIX}*"))


def create_uncompressed_text_pdf(path: Path, *, page_count: int = 3) -> Path:
    canvas = Canvas(str(path), pagesize=(595, 842), pageCompression=0)
    repeated_text = "HEFE PDF compactacao " * 240
    for page_index in range(page_count):
        canvas.setFont("Helvetica", 10)
        canvas.drawString(40, 780, f"Pagina {page_index + 1}")
        for row in range(24):
            canvas.drawString(40, 740 - row * 24, repeated_text)
        canvas.showPage()
    canvas.save()
    return path


def create_image_heavy_pdf(path: Path, image_path: Path) -> Path:
    image = Image.effect_noise((2400, 1800), 80).convert("RGB")
    image.save(image_path, format="PNG")
    canvas = Canvas(str(path), pagesize=(595, 842), pageCompression=1)
    canvas.drawImage(str(image_path), 30, 180, width=535, height=402)
    canvas.showPage()
    canvas.save()
    return path


def assert_error(
    captured: pytest.ExceptionInfo[PdfOperationError],
    code: PdfErrorCode,
    operation: str,
) -> None:
    assert captured.value.code == code
    assert captured.value.operation == operation


def test_parse_page_ranges_returns_zero_based_groups() -> None:
    assert parse_page_ranges("1-3, 5, 8 - 10", 10) == (
        (0, 1, 2),
        (4,),
        (7, 8, 9),
    )


@pytest.mark.parametrize(
    "expression",
    [
        "",
        " ",
        "0",
        "4",
        "3-2",
        "1-2, 2-3",
        "1,,2",
        "página 1",
    ],
)
def test_parse_page_ranges_rejects_invalid_or_repeated_pages(expression: str) -> None:
    with pytest.raises(ValueError):
        parse_page_ranges(expression, 3)


def test_merge_pdfs_preserves_order_sources_metadata_and_reports_commit(
    tmp_path: Path,
) -> None:
    first = create_distinct_pdf(
        tmp_path / "primeiro relatório.pdf",
        (101, 102),
        title="Primeiro documento",
    )
    second = create_distinct_pdf(
        tmp_path / "segundo relatório.pdf",
        (201,),
        title="Segundo documento",
    )
    originals = (first.read_bytes(), second.read_bytes())
    progress: list[tuple[int, int]] = []

    result = PdfExportService().merge_pdfs(
        [first, second],
        tmp_path / "resultado unido",
        progress_callback=lambda completed, total: progress.append((completed, total)),
    )

    assert result == tmp_path / "resultado unido.pdf"
    assert page_widths(result) == [101, 102, 201]
    assert PdfReader(result).metadata.title == "Primeiro documento"
    assert (first.read_bytes(), second.read_bytes()) == originals
    assert progress == [(0, 5), (1, 5), (2, 5), (3, 5), (4, 5), (5, 5)]
    assert not temporary_files(tmp_path)


def test_merge_pdfs_inserts_blank_separator_between_sources(
    tmp_path: Path,
) -> None:
    first = create_distinct_pdf(
        tmp_path / "primeiro.pdf",
        (101,),
        title="Primeiro",
    )
    second = create_distinct_pdf(
        tmp_path / "segundo.pdf",
        (201, 202),
        title="Segundo",
    )
    third = create_distinct_pdf(
        tmp_path / "terceiro.pdf",
        (301,),
        title="Terceiro",
    )
    originals = (first.read_bytes(), second.read_bytes(), third.read_bytes())
    progress: list[tuple[int, int]] = []

    result = PdfExportService().merge_pdfs(
        [first, second, third],
        tmp_path / "com separadores.pdf",
        insert_separator_pages=True,
        progress_callback=lambda completed, total: progress.append((completed, total)),
    )

    assert page_widths(result) == [101, 201, 201, 202, 301, 301]
    assert progress == [(step, 8) for step in range(9)]
    assert (first.read_bytes(), second.read_bytes(), third.read_bytes()) == originals
    assert not temporary_files(tmp_path)


def test_merge_pdfs_requires_two_sources(tmp_path: Path, sample_pdf: Path) -> None:
    destination = tmp_path / "resultado.pdf"

    with pytest.raises(ValueError):
        PdfExportService().merge_pdfs([sample_pdf], destination)

    assert not destination.exists()


@pytest.mark.parametrize(
    ("fixture_name", "expected_code"),
    [
        ("corrupt_pdf", PdfErrorCode.INVALID_PDF),
        ("encrypted_pdf", PdfErrorCode.PASSWORD_REQUIRED),
    ],
)
def test_merge_pdfs_rejects_invalid_source_before_writing(
    request: pytest.FixtureRequest,
    fixture_name: str,
    expected_code: PdfErrorCode,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    unusable = request.getfixturevalue(fixture_name)
    destination = tmp_path / "não deve existir.pdf"

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().merge_pdfs([sample_pdf, unusable], destination)

    assert_error(captured, expected_code, "merge")
    assert captured.value.file_name == unusable.name
    assert not destination.exists()
    assert not temporary_files(tmp_path)


def test_merge_pdfs_never_overwrites_a_source(
    sample_pdf: Path,
    single_page_pdf: Path,
) -> None:
    original = sample_pdf.read_bytes()

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().merge_pdfs(
            [sample_pdf, single_page_pdf],
            sample_pdf,
            allow_replace=True,
        )

    assert_error(captured, PdfErrorCode.ORIGINAL_OVERWRITE, "merge")
    assert sample_pdf.read_bytes() == original


def test_merge_pdfs_rejects_hard_link_to_source(
    sample_pdf: Path,
    single_page_pdf: Path,
    tmp_path: Path,
) -> None:
    alias = tmp_path / "atalho físico.pdf"
    try:
        os.link(sample_pdf, alias)
    except OSError as error:
        pytest.skip(f"Sistema de arquivos sem suporte a hard link: {error}")

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().merge_pdfs(
            [sample_pdf, single_page_pdf],
            alias,
            allow_replace=True,
        )

    assert_error(captured, PdfErrorCode.ORIGINAL_OVERWRITE, "merge")


def test_merge_pdfs_requires_explicit_replace_and_can_replace_atomically(
    tmp_path: Path,
) -> None:
    first = create_distinct_pdf(tmp_path / "a.pdf", (100,), title="A")
    second = create_distinct_pdf(tmp_path / "b.pdf", (200,), title="B")
    destination = tmp_path / "existente.pdf"
    destination.write_bytes(b"conteudo anterior")
    previous = destination.read_bytes()

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().merge_pdfs([first, second], destination)

    assert_error(captured, PdfErrorCode.DESTINATION_EXISTS, "merge")
    assert destination.read_bytes() == previous

    PdfExportService().merge_pdfs(
        [first, second],
        destination,
        allow_replace=True,
    )

    assert page_widths(destination) == [100, 200]
    assert not temporary_files(tmp_path)


def test_merge_pdfs_cancellation_removes_temporary_and_does_not_publish(
    tmp_path: Path,
) -> None:
    first = create_distinct_pdf(tmp_path / "a.pdf", (100, 101), title="A")
    second = create_distinct_pdf(tmp_path / "b.pdf", (200, 201), title="B")
    destination = tmp_path / "cancelado.pdf"
    cancelled = False
    progress: list[tuple[int, int]] = []

    def report(completed: int, total: int) -> None:
        nonlocal cancelled
        progress.append((completed, total))
        if completed == 1:
            cancelled = True

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().merge_pdfs(
            [first, second],
            destination,
            progress_callback=report,
            is_cancelled=lambda: cancelled,
        )

    assert_error(captured, PdfErrorCode.USER_CANCELLED, "merge")
    assert progress[-1] == (1, 6)
    assert not destination.exists()
    assert not temporary_files(tmp_path)


def test_merge_pdfs_cancellation_after_validation_preserves_existing_destination(
    tmp_path: Path,
) -> None:
    cancelled = False

    class CancellingDocumentService(PdfDocumentService):
        def inspect(self, path: str | Path):
            nonlocal cancelled
            metadata = super().inspect(path)
            if Path(path).name.startswith(TEMP_PREFIX):
                cancelled = True
            return metadata

    first = create_distinct_pdf(tmp_path / "a.pdf", (100,), title="A")
    second = create_distinct_pdf(tmp_path / "b.pdf", (200,), title="B")
    destination = tmp_path / "existente.pdf"
    destination.write_bytes(b"destino anterior")
    previous = destination.read_bytes()

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService(CancellingDocumentService()).merge_pdfs(
            [first, second],
            destination,
            allow_replace=True,
            is_cancelled=lambda: cancelled,
        )

    assert_error(captured, PdfErrorCode.USER_CANCELLED, "merge")
    assert destination.read_bytes() == previous
    assert not temporary_files(tmp_path)


def test_add_text_watermark_creates_valid_copy_and_preserves_source(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    original = sample_pdf.read_bytes()
    destination = tmp_path / "com_marca.pdf"
    progress: list[tuple[int, int]] = []

    result = PdfExportService().add_text_watermark(
        sample_pdf,
        destination,
        "CONFIDENCIAL",
        progress_callback=lambda completed, total: progress.append((completed, total)),
    )

    assert result == destination
    assert len(PdfReader(result).pages) == len(PdfReader(sample_pdf).pages)
    assert sample_pdf.read_bytes() == original
    assert progress == [(0, 5), (1, 5), (2, 5), (3, 5), (4, 5), (5, 5)]
    assert not temporary_files(tmp_path)


def test_add_page_numbers_creates_valid_copy_and_preserves_source(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    original = sample_pdf.read_bytes()
    destination = tmp_path / "numerado.pdf"
    progress: list[tuple[int, int]] = []

    result = PdfExportService().add_page_numbers(
        sample_pdf,
        destination,
        start_number=10,
        position="bottom-right",
        number_format="Pagina {page} de {total}",
        progress_callback=lambda completed, total: progress.append((completed, total)),
    )

    reader = PdfReader(result)
    assert result == destination
    assert len(reader.pages) == len(PdfReader(sample_pdf).pages)
    assert "Pagina 10 de 12" in (reader.pages[0].extract_text() or "")
    assert sample_pdf.read_bytes() == original
    assert progress == [(0, 5), (1, 5), (2, 5), (3, 5), (4, 5), (5, 5)]
    assert not temporary_files(tmp_path)


def test_add_page_numbers_applies_only_to_selected_pages(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "numerado_selecao.pdf"

    result = PdfExportService().add_page_numbers(
        sample_pdf,
        destination,
        start_number=10,
        number_format="{page} / {total}",
        page_numbers=(1,),
    )

    reader = PdfReader(result)
    first_text = reader.pages[0].extract_text() or ""
    second_text = reader.pages[1].extract_text() or ""
    third_text = reader.pages[2].extract_text() or ""
    assert "10 / 12" not in first_text
    assert "11 / 12" in second_text
    assert "12 / 12" not in third_text


def test_compress_pdf_creates_smaller_valid_copy_and_preserves_source(
    tmp_path: Path,
) -> None:
    source = create_uncompressed_text_pdf(tmp_path / "grande.pdf")
    original = source.read_bytes()
    destination = tmp_path / "compactado.pdf"
    progress: list[tuple[int, int]] = []

    result = PdfExportService().compress_pdf(
        source,
        destination,
        compression_level="strong",
        progress_callback=lambda completed, total: progress.append((completed, total)),
    )

    assert result.path == destination
    assert result.published
    assert result.source_size == source.stat().st_size
    assert result.candidate_size == destination.stat().st_size
    assert result.saved_bytes > 0
    assert result.reduction_percent > 0
    assert len(PdfReader(destination).pages) == len(PdfReader(source).pages)
    assert destination.stat().st_size < source.stat().st_size
    assert source.read_bytes() == original
    assert progress == [(0, 5), (1, 5), (2, 5), (3, 5), (4, 5), (5, 5)]
    assert not temporary_files(tmp_path)


def test_compress_pdf_strong_recompresses_large_images(
    tmp_path: Path,
) -> None:
    source = create_image_heavy_pdf(tmp_path / "com_imagem.pdf", tmp_path / "imagem.png")
    destination = tmp_path / "imagem_compactada.pdf"

    PdfExportService().compress_pdf(
        source,
        destination,
        compression_level="strong",
    )

    assert len(PdfReader(destination).pages) == 1
    assert destination.stat().st_size < source.stat().st_size * 0.7


def test_merge_pdfs_failed_output_validation_preserves_destination(
    tmp_path: Path,
) -> None:
    class RejectingDocumentService(PdfDocumentService):
        def inspect(self, path: str | Path):
            if Path(path).name.startswith(TEMP_PREFIX):
                raise PdfOperationError(
                    PdfErrorCode.INVALID_PDF,
                    file_name=Path(path).name,
                    operation="open",
                )
            return super().inspect(path)

    first = create_distinct_pdf(tmp_path / "a.pdf", (100,), title="A")
    second = create_distinct_pdf(tmp_path / "b.pdf", (200,), title="B")
    destination = tmp_path / "existente.pdf"
    destination.write_bytes(b"destino anterior")
    previous = destination.read_bytes()

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService(RejectingDocumentService()).merge_pdfs(
            [first, second],
            destination,
            allow_replace=True,
        )

    assert_error(captured, PdfErrorCode.INVALID_PDF, "merge")
    assert captured.value.file_name == destination.name
    assert destination.read_bytes() == previous
    assert not temporary_files(tmp_path)


def test_split_pdf_stages_groups_uses_predictable_names_and_reports_commit(
    tmp_path: Path,
) -> None:
    source = create_distinct_pdf(
        tmp_path / "prévia aleatória.pdf",
        (101, 102, 103, 104),
        title="Documento original",
    )
    original = source.read_bytes()
    destination = tmp_path / "saídas com acento"
    destination.mkdir()
    progress: list[tuple[int, int]] = []

    result = PdfExportService().split_pdf(
        source,
        destination,
        ((0,), (2, 3), (1,)),
        output_stem="relatório final",
        progress_callback=lambda completed, total: progress.append((completed, total)),
    )

    assert [path.name for path in result] == [
        "relatório final_pagina_001.pdf",
        "relatório final_paginas_003-004.pdf",
        "relatório final_pagina_002.pdf",
    ]
    assert [page_widths(path) for path in result] == [[101], [103, 104], [102]]
    assert all(PdfReader(path).metadata.title == "Documento original" for path in result)
    assert source.read_bytes() == original
    assert progress == [
        (0, 6),
        (1, 6),
        (2, 6),
        (3, 6),
        (4, 6),
        (5, 6),
        (6, 6),
    ]
    assert not temporary_files(destination)


def test_split_pdf_uses_bounded_name_for_non_contiguous_selection(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "selecionadas"
    destination.mkdir()

    result = PdfExportService().split_pdf(
        sample_pdf,
        destination,
        ((0, 2),),
        output_stem="📄" * 180,
    )

    assert result[0].name.endswith("_selecao_01.pdf")
    assert sum(1 if ord(character) <= 0xFFFF else 2 for character in result[0].name) <= 255
    assert len(PdfReader(result[0]).pages) == 2


@pytest.mark.parametrize(
    "groups",
    [
        (),
        ((),),
        ((0, 3),),
        ((-1,),),
        ((0, 1), (1, 2)),
    ],
)
def test_split_pdf_rejects_invalid_groups_before_writing(
    sample_pdf: Path,
    tmp_path: Path,
    groups: tuple[tuple[int, ...], ...],
) -> None:
    destination = tmp_path / "saidas"
    destination.mkdir()

    with pytest.raises(ValueError):
        PdfExportService().split_pdf(sample_pdf, destination, groups)

    assert not list(destination.iterdir())


@pytest.mark.parametrize("output_stem", ["", "..", "pasta/nome", "nome?.pdf", "nome."])
def test_split_pdf_rejects_unsafe_output_stem(
    sample_pdf: Path,
    tmp_path: Path,
    output_stem: str,
) -> None:
    destination = tmp_path / "saidas"
    destination.mkdir()

    with pytest.raises(ValueError):
        PdfExportService().split_pdf(
            sample_pdf,
            destination,
            ((0,),),
            output_stem=output_stem,
        )

    assert not list(destination.iterdir())


def test_split_pdf_detects_all_collisions_before_publishing(
    tmp_path: Path,
) -> None:
    source = create_distinct_pdf(tmp_path / "origem.pdf", (100, 200), title="Origem")
    destination = tmp_path / "saidas"
    destination.mkdir()
    collision = destination / "origem_pagina_002.pdf"
    collision.write_bytes(b"arquivo existente")
    previous = collision.read_bytes()

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().split_pdf(source, destination, ((0,), (1,)))

    assert_error(captured, PdfErrorCode.DESTINATION_EXISTS, "split")
    assert not (destination / "origem_pagina_001.pdf").exists()
    assert collision.read_bytes() == previous
    assert not temporary_files(destination)


def test_split_pdf_rejects_output_hard_linked_to_source(
    tmp_path: Path,
) -> None:
    source = create_distinct_pdf(tmp_path / "origem.pdf", (100,), title="Origem")
    destination = tmp_path / "saidas"
    destination.mkdir()
    output = destination / "origem_pagina_001.pdf"
    try:
        os.link(source, output)
    except OSError as error:
        pytest.skip(f"Sistema de arquivos sem suporte a hard link: {error}")

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().split_pdf(source, destination, ((0,),))

    assert_error(captured, PdfErrorCode.ORIGINAL_OVERWRITE, "split")
    assert source.read_bytes() == output.read_bytes()


def test_split_pdf_cancellation_publishes_nothing(
    tmp_path: Path,
) -> None:
    source = create_distinct_pdf(tmp_path / "origem.pdf", (100, 200, 300), title="Origem")
    destination = tmp_path / "saidas"
    destination.mkdir()
    cancelled = False

    def report(completed: int, _total: int) -> None:
        nonlocal cancelled
        if completed == 1:
            cancelled = True

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().split_pdf(
            source,
            destination,
            ((0,), (1,), (2,)),
            progress_callback=report,
            is_cancelled=lambda: cancelled,
        )

    assert_error(captured, PdfErrorCode.USER_CANCELLED, "split")
    assert not list(destination.iterdir())


def test_split_pdf_cancellation_after_all_validation_publishes_nothing(
    tmp_path: Path,
) -> None:
    cancelled = False

    class CancellingDocumentService(PdfDocumentService):
        def inspect(self, path: str | Path):
            nonlocal cancelled
            metadata = super().inspect(path)
            if Path(path).name.startswith(TEMP_PREFIX):
                cancelled = True
            return metadata

    source = create_distinct_pdf(tmp_path / "origem.pdf", (100, 200), title="Origem")
    destination = tmp_path / "saidas"
    destination.mkdir()

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService(CancellingDocumentService()).split_pdf(
            source,
            destination,
            ((0,), (1,)),
            is_cancelled=lambda: cancelled,
        )

    assert_error(captured, PdfErrorCode.USER_CANCELLED, "split")
    assert not list(destination.iterdir())


def test_split_pdf_rolls_back_new_outputs_when_commit_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    source = create_distinct_pdf(tmp_path / "origem.pdf", (100, 200), title="Origem")
    destination = tmp_path / "saidas"
    destination.mkdir()
    original_publish = service_module.publish_atomic
    calls = 0

    def fail_second_publish(
        temporary_path: Path,
        destination_path: Path,
        *,
        allow_replace: bool,
    ) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise PermissionError("falha simulada")
        original_publish(
            temporary_path,
            destination_path,
            allow_replace=allow_replace,
        )

    monkeypatch.setattr(service_module, "publish_atomic", fail_second_publish)

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().split_pdf(source, destination, ((0,), (1,)))

    assert_error(captured, PdfErrorCode.WRITE_PERMISSION, "split")
    assert calls == 2
    assert not list(destination.iterdir())


def test_split_pdf_reports_partial_output_when_rollback_is_blocked(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    source = create_distinct_pdf(tmp_path / "origem.pdf", (100, 200), title="Origem")
    destination = tmp_path / "saidas"
    destination.mkdir()
    original_publish = service_module.publish_atomic
    original_unlink = Path.unlink
    calls = 0
    first_published: Path | None = None

    def fail_second_publish(
        temporary_path: Path,
        destination_path: Path,
        *,
        allow_replace: bool,
    ) -> None:
        nonlocal calls, first_published
        calls += 1
        if calls == 2:
            raise PermissionError("falha simulada")
        original_publish(
            temporary_path,
            destination_path,
            allow_replace=allow_replace,
        )
        first_published = destination_path

    def block_first_output_cleanup(path: Path, missing_ok: bool = False) -> None:
        if first_published is not None and path == first_published:
            raise PermissionError("arquivo bloqueado")
        original_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(service_module, "publish_atomic", fail_second_publish)
    monkeypatch.setattr(Path, "unlink", block_first_output_cleanup)

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().split_pdf(source, destination, ((0,), (1,)))

    assert_error(captured, PdfErrorCode.PARTIAL_OUTPUT, "split")
    assert calls == 2
    assert first_published is not None
    assert captured.value.file_name == first_published.name
    assert list(destination.iterdir()) == [first_published]


def test_split_pdf_rejects_missing_destination_directory(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "pasta ausente"

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().split_pdf(sample_pdf, destination, ((0,),))

    assert_error(captured, PdfErrorCode.WRITE_PERMISSION, "split")
    assert not destination.exists()
