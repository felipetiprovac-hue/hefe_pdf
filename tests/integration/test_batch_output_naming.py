from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader

from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_conversion_service import PdfConversionService
from hefe_pdf.services.pdf_export_service import PdfExportService


def test_split_pdf_applies_prefix_and_suffix_to_every_output(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "pdfs"
    destination.mkdir()

    outputs = PdfExportService().split_pdf(
        sample_pdf,
        destination,
        ((0,), (1, 2)),
        output_prefix="cliente_",
        output_suffix="_revisado",
    )

    assert [path.name for path in outputs] == [
        f"cliente_{sample_pdf.stem}_revisado_pagina_001.pdf",
        f"cliente_{sample_pdf.stem}_revisado_paginas_002-003.pdf",
    ]
    assert [len(PdfReader(path).pages) for path in outputs] == [1, 2]


def test_split_pdf_detects_custom_name_collision_before_publishing(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "pdfs"
    destination.mkdir()
    collision = destination / f"lote_{sample_pdf.stem}_final_pagina_002.pdf"
    collision.write_bytes(b"existente")

    with pytest.raises(PdfOperationError) as captured:
        PdfExportService().split_pdf(
            sample_pdf,
            destination,
            ((0,), (1,)),
            output_prefix="lote_",
            output_suffix="_final",
        )

    assert captured.value.code == PdfErrorCode.DESTINATION_EXISTS
    assert not (destination / f"lote_{sample_pdf.stem}_final_pagina_001.pdf").exists()
    assert collision.read_bytes() == b"existente"


def test_pdf_to_images_applies_prefix_and_suffix_to_every_output(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "imagens"
    destination.mkdir()

    outputs = PdfConversionService().pdf_to_images(
        sample_pdf,
        destination,
        page_numbers=(0, 2),
        output_prefix="arquivo_",
        output_suffix="_web",
        dpi=72,
    )

    assert [path.name for path in outputs] == [
        f"arquivo_{sample_pdf.stem}_web_p001.png",
        f"arquivo_{sample_pdf.stem}_web_p003.png",
    ]
    assert all(path.stat().st_size > 0 for path in outputs)


def test_pdf_to_images_detects_custom_name_collision_before_publishing(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "imagens"
    destination.mkdir()
    collision = destination / f"arquivo_{sample_pdf.stem}_web_p003.png"
    collision.write_bytes(b"existente")

    with pytest.raises(PdfOperationError) as captured:
        PdfConversionService().pdf_to_images(
            sample_pdf,
            destination,
            page_numbers=(0, 2),
            output_prefix="arquivo_",
            output_suffix="_web",
            dpi=72,
        )

    assert captured.value.code == PdfErrorCode.DESTINATION_EXISTS
    assert not (destination / f"arquivo_{sample_pdf.stem}_web_p001.png").exists()
    assert collision.read_bytes() == b"existente"


@pytest.mark.parametrize("affix", ["pasta/nome", "nome?", "x" * 41])
def test_batch_services_reject_invalid_affixes_without_creating_outputs(
    sample_pdf: Path,
    tmp_path: Path,
    affix: str,
) -> None:
    destination = tmp_path / "saidas"
    destination.mkdir()

    with pytest.raises(ValueError):
        PdfExportService().split_pdf(
            sample_pdf,
            destination,
            ((0,),),
            output_prefix=affix,
        )
    with pytest.raises(ValueError):
        PdfConversionService().pdf_to_images(
            sample_pdf,
            destination,
            page_numbers=(0,),
            output_suffix=affix,
            dpi=72,
        )

    assert not list(destination.iterdir())
