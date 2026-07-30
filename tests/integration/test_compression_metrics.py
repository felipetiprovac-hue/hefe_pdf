from __future__ import annotations

import shutil
from pathlib import Path

from hefe_pdf.services.pdf_export_service import PdfExportService


class NonReducingExportService(PdfExportService):
    def _write_compressed_temporary(
        self,
        source: Path,
        temporary_path: Path,
        *,
        compression_level: str,
        completed: int,
        total: int,
        progress_callback,
        is_cancelled,
        operation: str,
    ) -> int:
        del compression_level, progress_callback, is_cancelled, operation
        shutil.copyfile(source, temporary_path)
        return max(completed, total - 2)


def test_compression_without_reduction_does_not_publish_or_replace(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "destino existente.pdf"
    destination.write_bytes(b"conteudo anterior")
    previous = destination.read_bytes()

    result = NonReducingExportService().compress_pdf(
        sample_pdf,
        destination,
        allow_replace=True,
    )

    assert not result.published
    assert result.path is None
    assert result.source_size == result.candidate_size
    assert result.saved_bytes == 0
    assert result.reduction_percent == 0
    assert destination.read_bytes() == previous
