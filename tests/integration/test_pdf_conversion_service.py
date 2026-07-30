from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader
from PySide6.QtCore import QMarginsF, Qt
from PySide6.QtGui import QPageSize, QPainter, QPdfWriter

from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_conversion_service import PdfConversionService
from hefe_pdf.services.pdf_document_service import PdfDocumentService
from hefe_pdf.utils.atomic_file import TEMP_PREFIX


def create_image(path: Path, size: tuple[int, int], color: str) -> Path:
    image = Image.new("RGB", size, color)
    image.save(path)
    return path


def temporary_files(directory: Path) -> list[Path]:
    return list(directory.glob(f"{TEMP_PREFIX}*"))


def create_marker_pdf(path: Path) -> Path:
    writer = QPdfWriter(str(path))
    writer.setResolution(72)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))

    painter = QPainter(writer)
    painter.fillRect(0, 0, 80, 80, Qt.GlobalColor.red)
    painter.fillRect(520, 760, 70, 70, Qt.GlobalColor.blue)
    painter.end()
    return path


def test_images_to_pdf_creates_valid_pdf_and_keeps_sources(
    qtbot,  # type: ignore[no-untyped-def]
    tmp_path: Path,
) -> None:
    first = create_image(tmp_path / "primeira imagem.png", (320, 180), "red")
    second = create_image(tmp_path / "segunda imagem.jpg", (180, 320), "blue")
    originals = (first.read_bytes(), second.read_bytes())
    destination = tmp_path / "album convertido"
    service = PdfConversionService()

    result = service.images_to_pdf([first, second], destination)

    assert result == tmp_path / "album convertido.pdf"
    assert PdfDocumentService().inspect(result).page_count == 2
    assert PdfReader(result).pages[0].mediabox.width > 0
    assert (first.read_bytes(), second.read_bytes()) == originals
    assert not temporary_files(tmp_path)


def test_images_to_pdf_accepts_explicit_rotations(
    qtbot,  # type: ignore[no-untyped-def]
    tmp_path: Path,
) -> None:
    first = create_image(tmp_path / "uma.png", (320, 180), "red")
    second = create_image(tmp_path / "duas.jpg", (180, 320), "blue")

    result = PdfConversionService().images_to_pdf(
        [first, second],
        tmp_path / "rotacionado.pdf",
        rotations=(90, 270),
    )

    assert result.exists()
    assert PdfDocumentService().inspect(result).page_count == 2
    assert not temporary_files(tmp_path)


def test_pdf_to_images_exports_pngs_with_predictable_names(
    qtbot,  # type: ignore[no-untyped-def]
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination_directory = tmp_path / "exportadas"
    destination_directory.mkdir()

    paths = PdfConversionService().pdf_to_images(
        sample_pdf,
        destination_directory,
        image_format="png",
    )

    assert len(paths) == 3
    assert paths[0].name.endswith("_p001.png")
    assert paths[1].name.endswith("_p002.png")
    assert paths[2].name.endswith("_p003.png")
    assert all(path.exists() for path in paths)
    assert not temporary_files(destination_directory)

    for path in paths:
        with Image.open(path) as image:
            assert image.width > 0
            assert image.height > 0


def test_pdf_to_images_applies_rotations_before_export(
    qtbot,  # type: ignore[no-untyped-def]
    tmp_path: Path,
) -> None:
    source = create_marker_pdf(tmp_path / "marcado.pdf")
    service = PdfConversionService()

    baseline_dir = tmp_path / "baseline"
    rotated_dir = tmp_path / "rotated"
    baseline_dir.mkdir()
    rotated_dir.mkdir()

    baseline_paths = service.pdf_to_images(source, baseline_dir, image_format="png")
    rotated_paths = service.pdf_to_images(
        source,
        rotated_dir,
        image_format="png",
        rotations=(180,),
    )

    with Image.open(baseline_paths[0]) as baseline, Image.open(rotated_paths[0]) as rotated:
        assert baseline.getpixel((20, 20))[:3] == (255, 0, 0)
        assert rotated.getpixel((rotated.width - 20, rotated.height - 20))[:3] == (255, 0, 0)
        assert rotated.getpixel((20, 20))[:3] != (255, 0, 0)


def test_images_to_pdf_rejects_unsupported_media(
    qtbot,  # type: ignore[no-untyped-def]
    tmp_path: Path,
) -> None:
    source = tmp_path / "arquivo.txt"
    source.write_text("não é uma imagem", encoding="utf-8")

    with pytest.raises(PdfOperationError) as captured:
        PdfConversionService().images_to_pdf([source], tmp_path / "saida.pdf")

    assert captured.value.code == PdfErrorCode.UNSUPPORTED_MEDIA
    assert captured.value.operation == "images_to_pdf"
