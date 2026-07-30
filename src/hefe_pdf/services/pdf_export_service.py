from __future__ import annotations

import errno
import os
import re
from collections.abc import Callable, Sequence
from contextlib import ExitStack, suppress
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.errors import EmptyFileError, PdfReadError, WrongPasswordError
from reportlab.lib.colors import Color
from reportlab.pdfgen.canvas import Canvas

from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.output_naming import build_output_stem
from hefe_pdf.services.pdf_document_service import PdfDocumentService, PdfMetadata
from hefe_pdf.utils.atomic_file import paths_refer_to_same_file, publish_atomic, temporary_sibling

ProgressCallback = Callable[[int, int], None]
CancellationCheck = Callable[[], bool]

_PAGE_RANGE_PATTERN = re.compile(r"^(?P<start>\d+)(?:\s*-\s*(?P<end>\d+))?$")
_INVALID_STEM_PATTERN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_MAX_COMPONENT_UTF16_UNITS = 255
_PAGE_NUMBER_POSITIONS = {
    "bottom-left",
    "bottom-center",
    "bottom-right",
    "top-left",
    "top-center",
    "top-right",
}
_HEADER_FOOTER_ALIGNMENTS = {"left", "center", "right"}
_HEADER_FOOTER_FONTS = {
    "Helvetica",
    "Helvetica-Bold",
    "Times-Roman",
    "Courier",
}
_PAGE_NUMBER_FORMATS = {
    "{page}",
    "Pagina {page}",
    "Pagina {page} de {total}",
    "{page} / {total}",
    "Documento - Pagina {page}",
}
_COMPRESSION_PROFILES = {
    "normal": {
        "copy_metadata": True,
        "image_quality": None,
        "image_max_dimension": None,
    },
    "strong": {
        "copy_metadata": False,
        "image_quality": 65,
        "image_max_dimension": 1600,
    },
    "maximum": {
        "copy_metadata": False,
        "image_quality": 45,
        "image_max_dimension": 1200,
    },
}


@dataclass(frozen=True, slots=True)
class CompressionResult:
    """Measured outcome of a compression attempt."""

    destination: Path
    source_size: int
    candidate_size: int
    published: bool

    @property
    def path(self) -> Path | None:
        return self.destination if self.published else None

    @property
    def saved_bytes(self) -> int:
        return self.source_size - self.candidate_size

    @property
    def reduction_percent(self) -> float:
        if self.source_size <= 0:
            return 0.0
        return self.saved_bytes * 100.0 / self.source_size


def parse_page_ranges(expression: str, page_count: int) -> tuple[tuple[int, ...], ...]:
    """Convert comma-separated, one-based page ranges into zero-based groups.

    For example, "1-3, 5" becomes ((0, 1, 2), (4,)). Repeated or
    overlapping pages are rejected.
    """

    if page_count < 1:
        raise ValueError("O documento deve conter pelo menos uma página.")

    normalized_expression = str(expression).strip()
    if not normalized_expression:
        raise ValueError("Informe ao menos uma página ou intervalo.")

    groups: list[tuple[int, ...]] = []
    seen_pages: set[int] = set()
    for raw_part in normalized_expression.split(","):
        part = raw_part.strip()
        match = _PAGE_RANGE_PATTERN.fullmatch(part)
        if match is None:
            raise ValueError(f'Intervalo inválido: "{part or raw_part}".')

        start = int(match.group("start"))
        end_group = match.group("end")
        end = start if end_group is None else int(end_group)
        if start < 1 or end < 1:
            raise ValueError("As páginas devem ser informadas a partir de 1.")
        if start > end:
            raise ValueError(f"O intervalo {start}-{end} está invertido.")
        if end > page_count:
            raise ValueError(f"A página {end} não existe neste documento.")

        group = tuple(range(start - 1, end))
        repeated = seen_pages.intersection(group)
        if repeated:
            repeated_page = min(repeated) + 1
            raise ValueError(f"A página {repeated_page} foi informada mais de uma vez.")
        seen_pages.update(group)
        groups.append(group)

    return tuple(groups)


class PdfExportService:
    """Join and split PDFs without importing Qt or presenting dialogs."""

    def __init__(self, document_service: PdfDocumentService | None = None) -> None:
        self._document_service = document_service or PdfDocumentService()

    def merge_pdfs(
        self,
        sources: Sequence[str | Path],
        destination: str | Path,
        *,
        allow_replace: bool = False,
        insert_separator_pages: bool = False,
        progress_callback: ProgressCallback | None = None,
        is_cancelled: CancellationCheck | None = None,
    ) -> Path:
        """Join PDFs in order and atomically publish one validated output.

        Progress is reported per copied page. The total also includes the
        transition to commit and the completed atomic publication.
        """

        operation = "merge"
        normalized_sources = self._normalize_sources(sources)
        if len(normalized_sources) < 2:
            raise ValueError("Selecione pelo menos dois arquivos PDF para juntar.")

        destination_path = self._normalize_pdf_destination(destination)
        self._raise_if_cancelled(is_cancelled, operation=operation)

        inspected_sources: list[PdfMetadata] = []
        for source in normalized_sources:
            self._raise_if_cancelled(is_cancelled, operation=operation)
            inspected_sources.append(
                self._inspect_for_operation(
                    source,
                    operation=operation,
                    file_name=source.name,
                )
            )
        metadata = tuple(inspected_sources)
        self._validate_merge_destination(
            normalized_sources,
            destination_path,
            allow_replace=allow_replace,
            operation=operation,
        )

        separator_count = len(normalized_sources) - 1 if insert_separator_pages else 0
        expected_page_count = sum(item.page_count for item in metadata) + separator_count
        total = expected_page_count + 2
        completed = 0
        self._report_progress(progress_callback, completed, total)

        try:
            with temporary_sibling(destination_path) as temporary_path:
                completed = self._write_merged_temporary(
                    normalized_sources,
                    metadata,
                    temporary_path,
                    insert_separator_pages=insert_separator_pages,
                    completed=completed,
                    total=total,
                    progress_callback=progress_callback,
                    is_cancelled=is_cancelled,
                    operation=operation,
                    destination_name=destination_path.name,
                )
                self._raise_if_cancelled(is_cancelled, operation=operation)
                output_metadata = self._inspect_for_operation(
                    temporary_path,
                    operation=operation,
                    file_name=destination_path.name,
                )
                if output_metadata.page_count != expected_page_count:
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=destination_path.name,
                        operation=operation,
                    )

                self._raise_if_cancelled(is_cancelled, operation=operation)
                self._report_progress(progress_callback, completed + 1, total)
                publish_atomic(
                    temporary_path,
                    destination_path,
                    allow_replace=allow_replace,
                )
        except PdfOperationError:
            raise
        except FileExistsError as error:
            raise PdfOperationError(
                PdfErrorCode.DESTINATION_EXISTS,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except MemoryError as error:
            raise PdfOperationError(
                PdfErrorCode.UNEXPECTED,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except OSError as error:
            raise self._os_error(
                error,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except (PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=destination_path.name,
                operation=operation,
            ) from error

        self._report_progress(progress_callback, completed + 2, total)
        return destination_path

    def split_pdf(
        self,
        source: str | Path,
        destination_directory: str | Path,
        groups: Sequence[Sequence[int]],
        *,
        output_stem: str | None = None,
        output_prefix: str = "",
        output_suffix: str = "",
        progress_callback: ProgressCallback | None = None,
        is_cancelled: CancellationCheck | None = None,
    ) -> tuple[Path, ...]:
        """Split a PDF into zero-based page groups and publish all-or-none.

        All outputs are staged and validated before commit. Existing destinations
        are never replaced. output_stem affects names only and lets a temporary
        preview retain the original document's predictable file names.
        """

        operation = "split"
        source_path = Path(source)
        destination_dir = Path(destination_directory)
        normalized_groups = self._normalize_groups(groups)
        base_stem = self._normalize_output_stem(
            source_path.stem if output_stem is None else output_stem,
        )
        normalized_stem = build_output_stem(
            base_stem,
            prefix=output_prefix,
            suffix=output_suffix,
        )
        self._raise_if_cancelled(is_cancelled, operation=operation)

        source_metadata = self._inspect_for_operation(
            source_path,
            operation=operation,
            file_name=source_path.name,
        )
        self._validate_groups(normalized_groups, source_metadata.page_count)
        output_paths = self._split_output_paths(
            normalized_stem,
            destination_dir,
            normalized_groups,
            source_metadata.page_count,
        )
        self._validate_split_destinations(
            source_path,
            destination_dir,
            output_paths,
            operation=operation,
        )

        page_total = sum(len(group) for group in normalized_groups)
        total = page_total + 2
        completed = 0
        self._report_progress(progress_callback, completed, total)

        try:
            with ExitStack() as stack:
                temporary_paths = tuple(
                    stack.enter_context(temporary_sibling(destination))
                    for destination in output_paths
                )
                completed = self._stage_split_outputs(
                    source_path,
                    source_metadata,
                    normalized_groups,
                    temporary_paths,
                    completed=completed,
                    total=total,
                    progress_callback=progress_callback,
                    is_cancelled=is_cancelled,
                    operation=operation,
                )

                for temporary_path, destination_path, group in zip(
                    temporary_paths,
                    output_paths,
                    normalized_groups,
                    strict=True,
                ):
                    self._raise_if_cancelled(is_cancelled, operation=operation)
                    output_metadata = self._inspect_for_operation(
                        temporary_path,
                        operation=operation,
                        file_name=destination_path.name,
                    )
                    if output_metadata.page_count != len(group):
                        raise PdfOperationError(
                            PdfErrorCode.INVALID_PDF,
                            file_name=destination_path.name,
                            operation=operation,
                        )
                    self._raise_if_cancelled(is_cancelled, operation=operation)

                self._raise_if_cancelled(is_cancelled, operation=operation)
                self._report_progress(progress_callback, completed + 1, total)
                self._publish_split_outputs(
                    temporary_paths,
                    output_paths,
                    operation=operation,
                )
        except PdfOperationError:
            raise
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_dir.name,
                operation=operation,
            ) from error
        except MemoryError as error:
            raise PdfOperationError(
                PdfErrorCode.UNEXPECTED,
                file_name=source_path.name,
                operation=operation,
            ) from error
        except OSError as error:
            raise self._os_error(
                error,
                file_name=destination_dir.name,
                operation=operation,
            ) from error
        except (PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=source_path.name,
                operation=operation,
            ) from error

        self._report_progress(progress_callback, completed + 2, total)
        return output_paths

    def add_text_watermark(
        self,
        source: str | Path,
        destination: str | Path,
        text: str,
        *,
        allow_replace: bool = False,
        progress_callback: ProgressCallback | None = None,
        is_cancelled: CancellationCheck | None = None,
    ) -> Path:
        operation = "watermark"
        source_path = Path(source)
        destination_path = self._normalize_pdf_destination(destination)
        watermark_text = str(text).strip()
        if not watermark_text:
            raise ValueError("Informe o texto da marca d'agua.")

        self._raise_if_cancelled(is_cancelled, operation=operation)
        source_metadata = self._inspect_for_operation(
            source_path,
            operation=operation,
            file_name=source_path.name,
        )
        self._validate_merge_destination(
            (source_path,),
            destination_path,
            allow_replace=allow_replace,
            operation=operation,
        )

        total = source_metadata.page_count + 2
        completed = 0
        self._report_progress(progress_callback, completed, total)

        try:
            with temporary_sibling(destination_path) as temporary_path:
                completed = self._write_watermarked_temporary(
                    source_path,
                    watermark_text,
                    temporary_path,
                    completed=completed,
                    total=total,
                    progress_callback=progress_callback,
                    is_cancelled=is_cancelled,
                    operation=operation,
                )
                self._raise_if_cancelled(is_cancelled, operation=operation)
                output_metadata = self._inspect_for_operation(
                    temporary_path,
                    operation=operation,
                    file_name=destination_path.name,
                )
                if output_metadata.page_count != source_metadata.page_count:
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=destination_path.name,
                        operation=operation,
                    )

                self._raise_if_cancelled(is_cancelled, operation=operation)
                self._report_progress(progress_callback, completed + 1, total)
                publish_atomic(
                    temporary_path,
                    destination_path,
                    allow_replace=allow_replace,
                )
        except PdfOperationError:
            raise
        except FileExistsError as error:
            raise PdfOperationError(
                PdfErrorCode.DESTINATION_EXISTS,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except OSError as error:
            raise self._os_error(
                error,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except (PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=destination_path.name,
                operation=operation,
            ) from error

        self._report_progress(progress_callback, completed + 2, total)
        return destination_path

    def add_page_numbers(
        self,
        source: str | Path,
        destination: str | Path,
        *,
        start_number: int = 1,
        position: str = "bottom-center",
        number_format: str = "{page}",
        page_numbers: Sequence[int] | None = None,
        font_size: int = 10,
        color: str = "#1A2430",
        opacity: float = 0.72,
        allow_replace: bool = False,
        progress_callback: ProgressCallback | None = None,
        is_cancelled: CancellationCheck | None = None,
    ) -> Path:
        operation = "page_numbers"
        source_path = Path(source)
        destination_path = self._normalize_pdf_destination(destination)
        normalized_start = int(start_number)
        normalized_position = str(position).strip()
        normalized_format = str(number_format).strip()
        normalized_font_size = int(font_size)
        normalized_color = str(color).strip().upper()
        normalized_opacity = float(opacity)
        if normalized_start < 1:
            raise ValueError("O numero inicial deve ser 1 ou maior.")
        if normalized_position not in _PAGE_NUMBER_POSITIONS:
            raise ValueError("A posicao da numeracao e invalida.")
        if normalized_format not in _PAGE_NUMBER_FORMATS:
            raise ValueError("O formato da numeracao e invalido.")

        if not 6 <= normalized_font_size <= 72:
            raise ValueError("O tamanho da fonte deve estar entre 6 e 72.")
        if re.fullmatch(r"#[0-9A-F]{6}", normalized_color) is None:
            raise ValueError("A cor da numeracao deve usar o formato #RRGGBB.")
        if not 0.1 <= normalized_opacity <= 1.0:
            raise ValueError("A opacidade deve estar entre 10% e 100%.")
        self._raise_if_cancelled(is_cancelled, operation=operation)
        source_metadata = self._inspect_for_operation(
            source_path,
            operation=operation,
            file_name=source_path.name,
        )
        if page_numbers is None:
            normalized_pages = tuple(range(source_metadata.page_count))
        else:
            normalized_pages = tuple(int(page) for page in page_numbers)
            if (
                not normalized_pages
                or len(set(normalized_pages)) != len(normalized_pages)
                or any(page < 0 or page >= source_metadata.page_count for page in normalized_pages)
            ):
                raise ValueError("As paginas escolhidas para numeracao sao invalidas.")
        self._validate_merge_destination(
            (source_path,),
            destination_path,
            allow_replace=allow_replace,
            operation=operation,
        )

        total = source_metadata.page_count + 2
        completed = 0
        self._report_progress(progress_callback, completed, total)

        try:
            with temporary_sibling(destination_path) as temporary_path:
                completed = self._write_page_numbered_temporary(
                    source_path,
                    temporary_path,
                    start_number=normalized_start,
                    position=normalized_position,
                    number_format=normalized_format,
                    page_numbers=normalized_pages,
                    page_count=source_metadata.page_count,
                    completed=completed,
                    font_size=normalized_font_size,
                    color=normalized_color,
                    opacity=normalized_opacity,
                    total=total,
                    progress_callback=progress_callback,
                    is_cancelled=is_cancelled,
                    operation=operation,
                )
                self._raise_if_cancelled(is_cancelled, operation=operation)
                output_metadata = self._inspect_for_operation(
                    temporary_path,
                    operation=operation,
                    file_name=destination_path.name,
                )
                if output_metadata.page_count != source_metadata.page_count:
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=destination_path.name,
                        operation=operation,
                    )

                self._raise_if_cancelled(is_cancelled, operation=operation)
                self._report_progress(progress_callback, completed + 1, total)
                publish_atomic(
                    temporary_path,
                    destination_path,
                    allow_replace=allow_replace,
                )
        except PdfOperationError:
            raise
        except FileExistsError as error:
            raise PdfOperationError(
                PdfErrorCode.DESTINATION_EXISTS,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except OSError as error:
            raise self._os_error(
                error,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except (PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=destination_path.name,
                operation=operation,
            ) from error

        self._report_progress(progress_callback, completed + 2, total)
        return destination_path

    def add_header_footer(
        self,
        source: str | Path,
        destination: str | Path,
        *,
        header_text: str = "",
        footer_text: str = "",
        header_alignment: str = "center",
        footer_alignment: str = "center",
        page_numbers: Sequence[int] | None = None,
        font_name: str = "Helvetica",
        font_size: int = 10,
        color: str = "#1A2430",
        allow_replace: bool = False,
        progress_callback: ProgressCallback | None = None,
        is_cancelled: CancellationCheck | None = None,
    ) -> Path:
        """Add literal header/footer text and publish a validated local copy."""

        operation = "header_footer"
        source_path = Path(source)
        destination_path = self._normalize_pdf_destination(destination)
        normalized_header = str(header_text).strip()
        normalized_footer = str(footer_text).strip()
        normalized_header_alignment = str(header_alignment).strip()
        normalized_footer_alignment = str(footer_alignment).strip()
        normalized_font_name = str(font_name).strip()
        normalized_font_size = int(font_size)
        normalized_color = str(color).strip().upper()

        if not normalized_header and not normalized_footer:
            raise ValueError("Informe pelo menos o cabecalho ou o rodape.")
        for text in (normalized_header, normalized_footer):
            if len(text) > 200 or "\n" in text or "\r" in text:
                raise ValueError("O cabecalho e o rodape devem ter uma unica linha.")
        if normalized_header_alignment not in _HEADER_FOOTER_ALIGNMENTS:
            raise ValueError("A posicao do cabecalho e invalida.")
        if normalized_footer_alignment not in _HEADER_FOOTER_ALIGNMENTS:
            raise ValueError("A posicao do rodape e invalida.")
        if normalized_font_name not in _HEADER_FOOTER_FONTS:
            raise ValueError("A fonte do cabecalho e rodape e invalida.")
        if not 6 <= normalized_font_size <= 72:
            raise ValueError("O tamanho da fonte deve estar entre 6 e 72.")
        if re.fullmatch(r"#[0-9A-F]{6}", normalized_color) is None:
            raise ValueError("A cor deve usar o formato #RRGGBB.")

        self._raise_if_cancelled(is_cancelled, operation=operation)
        source_metadata = self._inspect_for_operation(
            source_path,
            operation=operation,
            file_name=source_path.name,
        )
        if page_numbers is None:
            normalized_pages = tuple(range(source_metadata.page_count))
        else:
            normalized_pages = tuple(int(page) for page in page_numbers)
            if (
                not normalized_pages
                or len(set(normalized_pages)) != len(normalized_pages)
                or any(page < 0 or page >= source_metadata.page_count for page in normalized_pages)
            ):
                raise ValueError("As paginas escolhidas para cabecalho e rodape sao invalidas.")

        self._validate_merge_destination(
            (source_path,),
            destination_path,
            allow_replace=allow_replace,
            operation=operation,
        )
        total = source_metadata.page_count + 2
        completed = 0
        self._report_progress(progress_callback, completed, total)

        try:
            with temporary_sibling(destination_path) as temporary_path:
                completed = self._write_header_footer_temporary(
                    source_path,
                    temporary_path,
                    header_text=normalized_header,
                    footer_text=normalized_footer,
                    header_alignment=normalized_header_alignment,
                    footer_alignment=normalized_footer_alignment,
                    page_numbers=normalized_pages,
                    font_name=normalized_font_name,
                    font_size=normalized_font_size,
                    color=normalized_color,
                    completed=completed,
                    total=total,
                    progress_callback=progress_callback,
                    is_cancelled=is_cancelled,
                    operation=operation,
                )
                self._raise_if_cancelled(is_cancelled, operation=operation)
                output_metadata = self._inspect_for_operation(
                    temporary_path,
                    operation=operation,
                    file_name=destination_path.name,
                )
                if output_metadata.page_count != source_metadata.page_count:
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=destination_path.name,
                        operation=operation,
                    )

                self._raise_if_cancelled(is_cancelled, operation=operation)
                self._report_progress(progress_callback, completed + 1, total)
                publish_atomic(
                    temporary_path,
                    destination_path,
                    allow_replace=allow_replace,
                )
        except PdfOperationError:
            raise
        except FileExistsError as error:
            raise PdfOperationError(
                PdfErrorCode.DESTINATION_EXISTS,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except OSError as error:
            raise self._os_error(
                error,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except (PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=destination_path.name,
                operation=operation,
            ) from error

        self._report_progress(progress_callback, completed + 2, total)
        return destination_path

    def compress_pdf(
        self,
        source: str | Path,
        destination: str | Path,
        *,
        compression_level: str = "normal",
        allow_replace: bool = False,
        progress_callback: ProgressCallback | None = None,
        is_cancelled: CancellationCheck | None = None,
    ) -> CompressionResult:
        operation = "compress"
        source_path = Path(source)
        destination_path = self._normalize_pdf_destination(destination)
        normalized_level = str(compression_level).strip()
        if normalized_level not in _COMPRESSION_PROFILES:
            raise ValueError("O nivel de compactacao e invalido.")

        self._raise_if_cancelled(is_cancelled, operation=operation)
        source_metadata = self._inspect_for_operation(
            source_path,
            operation=operation,
            file_name=source_path.name,
        )
        self._validate_merge_destination(
            (source_path,),
            destination_path,
            allow_replace=allow_replace,
            operation=operation,
        )
        source_size = source_path.stat().st_size
        candidate_size = 0

        total = source_metadata.page_count + 2
        completed = 0
        self._report_progress(progress_callback, completed, total)

        try:
            with temporary_sibling(destination_path) as temporary_path:
                completed = self._write_compressed_temporary(
                    source_path,
                    temporary_path,
                    compression_level=normalized_level,
                    completed=completed,
                    total=total,
                    progress_callback=progress_callback,
                    is_cancelled=is_cancelled,
                    operation=operation,
                )
                self._raise_if_cancelled(is_cancelled, operation=operation)
                output_metadata = self._inspect_for_operation(
                    temporary_path,
                    operation=operation,
                    file_name=destination_path.name,
                )
                if output_metadata.page_count != source_metadata.page_count:
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=destination_path.name,
                        operation=operation,
                    )
                candidate_size = temporary_path.stat().st_size

                self._raise_if_cancelled(is_cancelled, operation=operation)
                self._report_progress(progress_callback, completed + 1, total)
                if candidate_size < source_size:
                    publish_atomic(
                        temporary_path,
                        destination_path,
                        allow_replace=allow_replace,
                    )
        except PdfOperationError:
            raise
        except FileExistsError as error:
            raise PdfOperationError(
                PdfErrorCode.DESTINATION_EXISTS,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except MemoryError as error:
            raise PdfOperationError(
                PdfErrorCode.UNEXPECTED,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except OSError as error:
            raise self._os_error(
                error,
                file_name=destination_path.name,
                operation=operation,
            ) from error
        except (PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=destination_path.name,
                operation=operation,
            ) from error

        self._report_progress(progress_callback, completed + 2, total)
        return CompressionResult(
            destination=destination_path,
            source_size=source_size,
            candidate_size=candidate_size,
            published=candidate_size < source_size,
        )

    @staticmethod
    def _normalize_sources(sources: Sequence[str | Path]) -> tuple[Path, ...]:
        if isinstance(sources, (str, Path)):
            raise ValueError("Informe uma lista de arquivos PDF para juntar.")
        return tuple(Path(source) for source in sources)

    @staticmethod
    def _normalize_groups(groups: Sequence[Sequence[int]]) -> tuple[tuple[int, ...], ...]:
        if isinstance(groups, (str, bytes)):
            raise ValueError("Informe grupos de páginas válidos.")
        normalized = tuple(tuple(int(page) for page in group) for group in groups)
        if not normalized or any(not group for group in normalized):
            raise ValueError("Informe ao menos um grupo de páginas não vazio.")
        return normalized

    @staticmethod
    def _normalize_output_stem(output_stem: str) -> str:
        normalized = str(output_stem).strip()
        if (
            not normalized
            or normalized in {".", ".."}
            or _INVALID_STEM_PATTERN.search(normalized) is not None
            or normalized.endswith((".", " "))
        ):
            raise ValueError("O nome base dos arquivos de saída é inválido.")
        return normalized

    @staticmethod
    def _validate_groups(groups: tuple[tuple[int, ...], ...], page_count: int) -> None:
        pages = [page for group in groups for page in group]
        if any(page < 0 or page >= page_count for page in pages):
            raise ValueError("A seleção contém uma página que não existe no documento.")
        if len(set(pages)) != len(pages):
            raise ValueError("A seleção não pode repetir páginas entre os grupos.")

    @staticmethod
    def _normalize_pdf_destination(destination: str | Path) -> Path:
        destination_path = Path(destination)
        if destination_path.suffix.lower() != ".pdf":
            destination_path = destination_path.with_suffix(".pdf")
        return destination_path

    @staticmethod
    def _validate_merge_destination(
        sources: tuple[Path, ...],
        destination: Path,
        *,
        allow_replace: bool,
        operation: str,
    ) -> None:
        for source in sources:
            if paths_refer_to_same_file(source, destination):
                raise PdfOperationError(
                    PdfErrorCode.ORIGINAL_OVERWRITE,
                    file_name=source.name,
                    operation=operation,
                )
        if destination.exists() and not allow_replace:
            raise PdfOperationError(
                PdfErrorCode.DESTINATION_EXISTS,
                file_name=destination.name,
                operation=operation,
            )
        if not destination.parent.exists() or not destination.parent.is_dir():
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination.name,
                operation=operation,
            )

    @staticmethod
    def _split_output_paths(
        output_stem: str,
        destination_directory: Path,
        groups: tuple[tuple[int, ...], ...],
        page_count: int,
    ) -> tuple[Path, ...]:
        width = max(3, len(str(page_count)))
        group_width = max(2, len(str(len(groups))))
        output_paths: list[Path] = []
        for group_number, group in enumerate(groups, start=1):
            displayed_pages = tuple(page + 1 for page in group)
            if len(displayed_pages) == 1:
                suffix = f"pagina_{displayed_pages[0]:0{width}d}"
            elif displayed_pages == tuple(range(displayed_pages[0], displayed_pages[-1] + 1)):
                suffix = f"paginas_{displayed_pages[0]:0{width}d}-{displayed_pages[-1]:0{width}d}"
            else:
                suffix = f"selecao_{group_number:0{group_width}d}"
            file_tail = f"_{suffix}.pdf"
            directory_units = PdfExportService._utf16_units(str(destination_directory))
            full_path_budget = 240 - directory_units - PdfExportService._utf16_units(file_tail) - 1
            stem_budget = min(
                _MAX_COMPONENT_UTF16_UNITS - PdfExportService._utf16_units(file_tail),
                full_path_budget,
            )
            bounded_stem = PdfExportService._truncate_utf16(output_stem, stem_budget).rstrip(". ")
            output_paths.append(destination_directory / f"{bounded_stem or 'documento'}{file_tail}")
        return tuple(output_paths)

    @staticmethod
    def _utf16_units(value: str) -> int:
        return sum(1 if ord(character) <= 0xFFFF else 2 for character in value)

    @staticmethod
    def _truncate_utf16(value: str, maximum_units: int) -> str:
        if maximum_units < 1:
            return ""
        result: list[str] = []
        used_units = 0
        for character in value:
            character_units = 1 if ord(character) <= 0xFFFF else 2
            if used_units + character_units > maximum_units:
                break
            result.append(character)
            used_units += character_units
        return "".join(result)

    @staticmethod
    def _validate_split_destinations(
        source: Path,
        destination_directory: Path,
        output_paths: tuple[Path, ...],
        *,
        operation: str,
    ) -> None:
        if not destination_directory.exists() or not destination_directory.is_dir():
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_directory.name,
                operation=operation,
            )
        if len(set(output_paths)) != len(output_paths):
            raise ValueError("Os grupos gerariam arquivos de saída com nomes repetidos.")

        for output_path in output_paths:
            if paths_refer_to_same_file(source, output_path):
                raise PdfOperationError(
                    PdfErrorCode.ORIGINAL_OVERWRITE,
                    file_name=source.name,
                    operation=operation,
                )
            if output_path.exists():
                raise PdfOperationError(
                    PdfErrorCode.DESTINATION_EXISTS,
                    file_name=output_path.name,
                    operation=operation,
                )

    def _write_merged_temporary(
        self,
        sources: tuple[Path, ...],
        metadata: tuple[PdfMetadata, ...],
        temporary_path: Path,
        *,
        insert_separator_pages: bool,
        completed: int,
        total: int,
        progress_callback: ProgressCallback | None,
        is_cancelled: CancellationCheck | None,
        operation: str,
        destination_name: str,
    ) -> int:
        writer = PdfWriter()
        try:
            with ExitStack() as stack:
                for source_index, (source, inspected) in enumerate(
                    zip(sources, metadata, strict=True)
                ):
                    self._raise_if_cancelled(is_cancelled, operation=operation)
                    stream = stack.enter_context(source.open("rb"))
                    reader = PdfReader(stream, strict=False)
                    if reader.is_encrypted:
                        raise PdfOperationError(
                            PdfErrorCode.PASSWORD_REQUIRED,
                            file_name=source.name,
                            operation=operation,
                        )
                    if len(reader.pages) != inspected.page_count:
                        raise PdfOperationError(
                            PdfErrorCode.INVALID_PDF,
                            file_name=source.name,
                            operation=operation,
                        )

                    if insert_separator_pages and source_index:
                        self._raise_if_cancelled(is_cancelled, operation=operation)
                        first_page = reader.pages[0]
                        writer.add_blank_page(
                            width=first_page.mediabox.width,
                            height=first_page.mediabox.height,
                        )
                        completed += 1
                        self._report_progress(progress_callback, completed, total)

                    if source_index == 0:
                        self._copy_metadata(reader, writer)

                    for page in reader.pages:
                        self._raise_if_cancelled(is_cancelled, operation=operation)
                        writer.add_page(page)
                        completed += 1
                        self._report_progress(progress_callback, completed, total)

                self._raise_if_cancelled(is_cancelled, operation=operation)
                with temporary_path.open("wb") as destination_stream:
                    writer.write(destination_stream)
                    destination_stream.flush()
                    os.fsync(destination_stream.fileno())
        except PdfOperationError:
            raise
        except FileNotFoundError as error:
            file_name = Path(error.filename).name if error.filename else ""
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=file_name,
                operation=operation,
            ) from error
        except PermissionError as error:
            file_name = Path(error.filename).name if error.filename else destination_name
            code = (
                PdfErrorCode.WRITE_PERMISSION
                if file_name == temporary_path.name
                else PdfErrorCode.READ_PERMISSION
            )
            raise PdfOperationError(code, file_name=file_name, operation=operation) from error
        except WrongPasswordError as error:
            raise PdfOperationError(
                PdfErrorCode.WRONG_PASSWORD,
                operation=operation,
            ) from error
        except (EmptyFileError, PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=destination_name,
                operation=operation,
            ) from error

        return completed

    def _write_watermarked_temporary(
        self,
        source: Path,
        text: str,
        temporary_path: Path,
        *,
        completed: int,
        total: int,
        progress_callback: ProgressCallback | None,
        is_cancelled: CancellationCheck | None,
        operation: str,
    ) -> int:
        writer = PdfWriter()
        try:
            with source.open("rb") as source_stream:
                reader = PdfReader(source_stream, strict=False)
                if reader.is_encrypted:
                    raise PdfOperationError(
                        PdfErrorCode.PASSWORD_REQUIRED,
                        file_name=source.name,
                        operation=operation,
                    )

                self._copy_metadata(reader, writer)
                for page in reader.pages:
                    self._raise_if_cancelled(is_cancelled, operation=operation)
                    width = float(page.mediabox.width)
                    height = float(page.mediabox.height)
                    overlay = self._watermark_overlay(width, height, text)
                    overlay_reader = PdfReader(overlay, strict=False)
                    writer.add_page(page)
                    writer.pages[-1].merge_page(overlay_reader.pages[0])
                    completed += 1
                    self._report_progress(progress_callback, completed, total)

                self._raise_if_cancelled(is_cancelled, operation=operation)
                with temporary_path.open("wb") as destination_stream:
                    writer.write(destination_stream)
                    destination_stream.flush()
                    os.fsync(destination_stream.fileno())
        except PdfOperationError:
            raise
        except FileNotFoundError as error:
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=source.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            file_name = Path(error.filename).name if error.filename else source.name
            code = (
                PdfErrorCode.READ_PERMISSION
                if file_name == source.name
                else PdfErrorCode.WRITE_PERMISSION
            )
            raise PdfOperationError(code, file_name=file_name, operation=operation) from error
        except WrongPasswordError as error:
            raise PdfOperationError(
                PdfErrorCode.WRONG_PASSWORD,
                file_name=source.name,
                operation=operation,
            ) from error
        except (EmptyFileError, PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=source.name,
                operation=operation,
            ) from error

        return completed

    @staticmethod
    def _watermark_overlay(width: float, height: float, text: str) -> BytesIO:
        buffer = BytesIO()
        canvas = Canvas(buffer, pagesize=(width, height), pageCompression=1)
        font_size = max(18, min(72, round(min(width, height) / 9)))
        canvas.saveState()
        canvas.setFillColor(Color(0.4, 0.44, 0.52, alpha=0.18))
        canvas.setFont("Helvetica-Bold", font_size)
        canvas.translate(width / 2, height / 2)
        canvas.rotate(35)
        canvas.drawCentredString(0, -font_size / 3, text[:160])
        canvas.restoreState()
        canvas.save()
        buffer.seek(0)
        return buffer

    def _write_page_numbered_temporary(
        self,
        source: Path,
        temporary_path: Path,
        *,
        start_number: int,
        position: str,
        number_format: str,
        page_numbers: tuple[int, ...],
        page_count: int,
        completed: int,
        total: int,
        font_size: int,
        color: str,
        opacity: float,
        progress_callback: ProgressCallback | None,
        is_cancelled: CancellationCheck | None,
        operation: str,
    ) -> int:
        writer = PdfWriter()
        try:
            with source.open("rb") as source_stream:
                reader = PdfReader(source_stream, strict=False)
                if reader.is_encrypted:
                    raise PdfOperationError(
                        PdfErrorCode.PASSWORD_REQUIRED,
                        file_name=source.name,
                        operation=operation,
                    )

                self._copy_metadata(reader, writer)
                selected_pages = set(page_numbers)
                for page_index, page in enumerate(reader.pages):
                    self._raise_if_cancelled(is_cancelled, operation=operation)
                    displayed_number = start_number + page_index
                    final_number = start_number + page_count - 1
                    text = number_format.format(
                        page=displayed_number,
                        total=final_number,
                    )
                    writer.add_page(page)
                    if page_index in selected_pages:
                        overlay = self._page_number_overlay(
                            float(page.mediabox.width),
                            float(page.mediabox.height),
                            text,
                            position,
                            font_size,
                            color,
                            opacity,
                        )
                        overlay_reader = PdfReader(overlay, strict=False)
                        writer.pages[-1].merge_page(overlay_reader.pages[0])
                    completed += 1
                    self._report_progress(progress_callback, completed, total)

                self._raise_if_cancelled(is_cancelled, operation=operation)
                with temporary_path.open("wb") as destination_stream:
                    writer.write(destination_stream)
                    destination_stream.flush()
                    os.fsync(destination_stream.fileno())
        except PdfOperationError:
            raise
        except FileNotFoundError as error:
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=source.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            file_name = Path(error.filename).name if error.filename else source.name
            code = (
                PdfErrorCode.READ_PERMISSION
                if file_name == source.name
                else PdfErrorCode.WRITE_PERMISSION
            )
            raise PdfOperationError(code, file_name=file_name, operation=operation) from error
        except WrongPasswordError as error:
            raise PdfOperationError(
                PdfErrorCode.WRONG_PASSWORD,
                file_name=source.name,
                operation=operation,
            ) from error
        except (EmptyFileError, PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=source.name,
                operation=operation,
            ) from error

        return completed

    @staticmethod
    def _page_number_overlay(
        width: float,
        height: float,
        text: str,
        position: str,
        font_size: int,
        color: str,
        opacity: float,
    ) -> BytesIO:
        margin = 36
        x = width / 2
        y = margin
        alignment = "center"
        vertical, horizontal = position.split("-", maxsplit=1)
        if vertical == "top":
            y = height - margin
        if horizontal == "left":
            x = margin
            alignment = "left"
        elif horizontal == "right":
            x = width - margin
            alignment = "right"

        buffer = BytesIO()
        canvas = Canvas(buffer, pagesize=(width, height), pageCompression=1)
        canvas.saveState()
        red = int(color[1:3], 16) / 255
        green = int(color[3:5], 16) / 255
        blue = int(color[5:7], 16) / 255
        canvas.setFillColor(Color(red, green, blue, alpha=opacity))
        canvas.setFont("Helvetica", font_size)
        if alignment == "left":
            canvas.drawString(x, y, text)
        elif alignment == "right":
            canvas.drawRightString(x, y, text)
        else:
            canvas.drawCentredString(x, y, text)
        canvas.restoreState()
        canvas.save()
        buffer.seek(0)
        return buffer

    def _write_header_footer_temporary(
        self,
        source: Path,
        temporary_path: Path,
        *,
        header_text: str,
        footer_text: str,
        header_alignment: str,
        footer_alignment: str,
        page_numbers: tuple[int, ...],
        font_name: str,
        font_size: int,
        color: str,
        completed: int,
        total: int,
        progress_callback: ProgressCallback | None,
        is_cancelled: CancellationCheck | None,
        operation: str,
    ) -> int:
        writer = PdfWriter()
        try:
            with source.open("rb") as source_stream:
                reader = PdfReader(source_stream, strict=False)
                if reader.is_encrypted:
                    raise PdfOperationError(
                        PdfErrorCode.PASSWORD_REQUIRED,
                        file_name=source.name,
                        operation=operation,
                    )

                self._copy_metadata(reader, writer)
                selected_pages = set(page_numbers)
                for page_index, page in enumerate(reader.pages):
                    self._raise_if_cancelled(is_cancelled, operation=operation)
                    writer.add_page(page)
                    if page_index in selected_pages:
                        overlay = self._header_footer_overlay(
                            float(page.mediabox.width),
                            float(page.mediabox.height),
                            header_text=header_text,
                            footer_text=footer_text,
                            header_alignment=header_alignment,
                            footer_alignment=footer_alignment,
                            font_name=font_name,
                            font_size=font_size,
                            color=color,
                        )
                        overlay_reader = PdfReader(overlay, strict=False)
                        writer.pages[-1].merge_page(overlay_reader.pages[0])
                    completed += 1
                    self._report_progress(progress_callback, completed, total)

                self._raise_if_cancelled(is_cancelled, operation=operation)
                with temporary_path.open("wb") as destination_stream:
                    writer.write(destination_stream)
                    destination_stream.flush()
                    os.fsync(destination_stream.fileno())
        except PdfOperationError:
            raise
        except FileNotFoundError as error:
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=source.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            file_name = Path(error.filename).name if error.filename else source.name
            code = (
                PdfErrorCode.READ_PERMISSION
                if file_name == source.name
                else PdfErrorCode.WRITE_PERMISSION
            )
            raise PdfOperationError(
                code,
                file_name=file_name,
                operation=operation,
            ) from error
        except WrongPasswordError as error:
            raise PdfOperationError(
                PdfErrorCode.WRONG_PASSWORD,
                file_name=source.name,
                operation=operation,
            ) from error
        except (EmptyFileError, PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=source.name,
                operation=operation,
            ) from error

        return completed

    @staticmethod
    def _header_footer_overlay(
        width: float,
        height: float,
        *,
        header_text: str,
        footer_text: str,
        header_alignment: str,
        footer_alignment: str,
        font_name: str,
        font_size: int,
        color: str,
    ) -> BytesIO:
        margin = 36
        buffer = BytesIO()
        canvas = Canvas(buffer, pagesize=(width, height), pageCompression=1)
        canvas.saveState()
        red = int(color[1:3], 16) / 255
        green = int(color[3:5], 16) / 255
        blue = int(color[5:7], 16) / 255
        canvas.setFillColor(Color(red, green, blue))
        canvas.setFont(font_name, font_size)

        def draw(text: str, y: float, alignment: str) -> None:
            if not text:
                return
            if alignment == "left":
                canvas.drawString(margin, y, text)
            elif alignment == "right":
                canvas.drawRightString(width - margin, y, text)
            else:
                canvas.drawCentredString(width / 2, y, text)

        draw(header_text, height - margin, header_alignment)
        draw(footer_text, margin, footer_alignment)
        canvas.restoreState()
        canvas.save()
        buffer.seek(0)
        return buffer

    def _write_compressed_temporary(
        self,
        source: Path,
        temporary_path: Path,
        *,
        compression_level: str,
        completed: int,
        total: int,
        progress_callback: ProgressCallback | None,
        is_cancelled: CancellationCheck | None,
        operation: str,
    ) -> int:
        writer = PdfWriter()
        profile = _COMPRESSION_PROFILES[compression_level]
        try:
            with source.open("rb") as source_stream:
                reader = PdfReader(source_stream, strict=False)
                if reader.is_encrypted:
                    raise PdfOperationError(
                        PdfErrorCode.PASSWORD_REQUIRED,
                        file_name=source.name,
                        operation=operation,
                    )

                if profile["copy_metadata"]:
                    self._copy_metadata(reader, writer)

                for page in reader.pages:
                    self._raise_if_cancelled(is_cancelled, operation=operation)
                    writer.add_page(page)
                    writer_page = writer.pages[-1]
                    self._recompress_page_images(
                        writer_page,
                        quality=profile["image_quality"],
                        max_dimension=profile["image_max_dimension"],
                    )
                    writer_page.compress_content_streams()
                    completed += 1
                    self._report_progress(progress_callback, completed, total)

                if compression_level in {"strong", "maximum"}:
                    writer.compress_identical_objects(
                        remove_duplicates=True,
                        remove_unreferenced=True,
                    )

                self._raise_if_cancelled(is_cancelled, operation=operation)
                with temporary_path.open("wb") as destination_stream:
                    writer.write(destination_stream)
                    destination_stream.flush()
                    os.fsync(destination_stream.fileno())
        except PdfOperationError:
            raise
        except FileNotFoundError as error:
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=source.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            file_name = Path(error.filename).name if error.filename else source.name
            code = (
                PdfErrorCode.READ_PERMISSION
                if file_name == source.name
                else PdfErrorCode.WRITE_PERMISSION
            )
            raise PdfOperationError(code, file_name=file_name, operation=operation) from error
        except WrongPasswordError as error:
            raise PdfOperationError(
                PdfErrorCode.WRONG_PASSWORD,
                file_name=source.name,
                operation=operation,
            ) from error
        except (EmptyFileError, PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=source.name,
                operation=operation,
            ) from error

        return completed

    @staticmethod
    def _recompress_page_images(
        page: object,
        *,
        quality: object,
        max_dimension: object,
    ) -> None:
        if quality is None or max_dimension is None:
            return
        normalized_quality = int(quality)
        normalized_max_dimension = int(max_dimension)
        for image_file in page.images:  # type: ignore[attr-defined]
            try:
                if image_file.is_inline:
                    continue
                image = image_file.image
                if image is None:
                    continue
                prepared = PdfExportService._prepare_image_for_compression(
                    image,
                    max_dimension=normalized_max_dimension,
                )
                image_file.replace(
                    prepared,
                    quality=normalized_quality,
                    optimize=True,
                    progressive=True,
                )
            except (OSError, TypeError, ValueError):
                continue

    @staticmethod
    def _prepare_image_for_compression(
        image: Image.Image,
        *,
        max_dimension: int,
    ) -> Image.Image:
        prepared = image.copy()
        if prepared.mode in {"RGBA", "LA"} or (
            prepared.mode == "P" and "transparency" in prepared.info
        ):
            alpha = prepared.convert("RGBA")
            background = Image.new("RGB", alpha.size, "white")
            background.paste(alpha, mask=alpha.getchannel("A"))
            prepared = background
        elif prepared.mode != "RGB":
            prepared = prepared.convert("RGB")

        largest_side = max(prepared.size)
        if largest_side > max_dimension:
            ratio = max_dimension / largest_side
            target_size = (
                max(1, round(prepared.width * ratio)),
                max(1, round(prepared.height * ratio)),
            )
            prepared = prepared.resize(target_size, Image.Resampling.LANCZOS)
        return prepared

    def _stage_split_outputs(
        self,
        source: Path,
        source_metadata: PdfMetadata,
        groups: tuple[tuple[int, ...], ...],
        temporary_paths: tuple[Path, ...],
        *,
        completed: int,
        total: int,
        progress_callback: ProgressCallback | None,
        is_cancelled: CancellationCheck | None,
        operation: str,
    ) -> int:
        try:
            with source.open("rb") as source_stream:
                reader = PdfReader(source_stream, strict=False)
                if reader.is_encrypted:
                    raise PdfOperationError(
                        PdfErrorCode.PASSWORD_REQUIRED,
                        file_name=source.name,
                        operation=operation,
                    )
                if len(reader.pages) != source_metadata.page_count:
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=source.name,
                        operation=operation,
                    )

                for group, temporary_path in zip(groups, temporary_paths, strict=True):
                    self._raise_if_cancelled(is_cancelled, operation=operation)
                    writer = PdfWriter()
                    self._copy_metadata(reader, writer)
                    for page_index in group:
                        self._raise_if_cancelled(is_cancelled, operation=operation)
                        writer.add_page(reader.pages[page_index])
                        completed += 1
                        self._report_progress(progress_callback, completed, total)

                    with temporary_path.open("wb") as destination_stream:
                        writer.write(destination_stream)
                        destination_stream.flush()
                        os.fsync(destination_stream.fileno())
        except PdfOperationError:
            raise
        except FileNotFoundError as error:
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=source.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            file_name = Path(error.filename).name if error.filename else source.name
            code = (
                PdfErrorCode.READ_PERMISSION
                if file_name == source.name
                else PdfErrorCode.WRITE_PERMISSION
            )
            raise PdfOperationError(code, file_name=file_name, operation=operation) from error
        except WrongPasswordError as error:
            raise PdfOperationError(
                PdfErrorCode.WRONG_PASSWORD,
                file_name=source.name,
                operation=operation,
            ) from error
        except (EmptyFileError, PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=source.name,
                operation=operation,
            ) from error

        return completed

    @staticmethod
    def _publish_split_outputs(
        temporary_paths: tuple[Path, ...],
        output_paths: tuple[Path, ...],
        *,
        operation: str,
    ) -> None:
        published_paths: list[Path] = []
        current_destination: Path | None = None
        try:
            for temporary_path, destination_path in zip(
                temporary_paths,
                output_paths,
                strict=True,
            ):
                current_destination = destination_path
                publish_atomic(temporary_path, destination_path, allow_replace=False)
                published_paths.append(destination_path)
        except FileExistsError as error:
            raise PdfExportService._split_publish_error(
                PdfErrorCode.DESTINATION_EXISTS,
                current_destination,
                published_paths,
                operation=operation,
            ) from error
        except PermissionError as error:
            raise PdfExportService._split_publish_error(
                PdfErrorCode.WRITE_PERMISSION,
                current_destination,
                published_paths,
                operation=operation,
            ) from error
        except OSError as error:
            code = (
                PdfErrorCode.DISK_FULL if error.errno == errno.ENOSPC else PdfErrorCode.UNEXPECTED
            )
            raise PdfExportService._split_publish_error(
                code,
                current_destination,
                published_paths,
                operation=operation,
            ) from error
        except Exception as error:  # noqa: BLE001 - sanitized service boundary
            raise PdfExportService._split_publish_error(
                PdfErrorCode.UNEXPECTED,
                current_destination,
                published_paths,
                operation=operation,
            ) from error

    @staticmethod
    def _split_publish_error(
        code: PdfErrorCode,
        current_destination: Path | None,
        published_paths: list[Path],
        *,
        operation: str,
    ) -> PdfOperationError:
        remaining_paths = PdfExportService._remove_published_outputs(published_paths)
        if remaining_paths:
            return PdfOperationError(
                PdfErrorCode.PARTIAL_OUTPUT,
                file_name=remaining_paths[0].name,
                operation=operation,
            )
        return PdfOperationError(
            code,
            file_name=current_destination.name if current_destination else "",
            operation=operation,
        )

    @staticmethod
    def _remove_published_outputs(paths: list[Path]) -> tuple[Path, ...]:
        remaining_paths: list[Path] = []
        for path in reversed(paths):
            # Never expand cleanup beyond exact files published by this call.
            with suppress(OSError):
                path.unlink(missing_ok=True)
            try:
                still_exists = path.exists()
            except OSError:
                still_exists = True
            if still_exists:
                remaining_paths.append(path)
        remaining_paths.reverse()
        return tuple(remaining_paths)

    def _inspect_for_operation(
        self,
        path: Path,
        *,
        operation: str,
        file_name: str,
    ) -> PdfMetadata:
        try:
            return self._document_service.inspect(path)
        except PdfOperationError as error:
            raise PdfOperationError(
                error.code,
                file_name=file_name,
                operation=operation,
            ) from error

    @staticmethod
    def _copy_metadata(reader: PdfReader, writer: PdfWriter) -> None:
        try:
            metadata = reader.metadata
        except (AttributeError, TypeError, ValueError):
            return
        if not metadata:
            return
        safe_metadata = {
            str(key): str(value)
            for key, value in metadata.items()
            if str(key).startswith("/") and value is not None
        }
        if safe_metadata:
            writer.add_metadata(safe_metadata)

    @staticmethod
    def _raise_if_cancelled(
        is_cancelled: CancellationCheck | None,
        *,
        operation: str,
    ) -> None:
        if is_cancelled is not None and is_cancelled():
            raise PdfOperationError(PdfErrorCode.USER_CANCELLED, operation=operation)

    @staticmethod
    def _report_progress(
        progress_callback: ProgressCallback | None,
        completed: int,
        total: int,
    ) -> None:
        if progress_callback is not None:
            progress_callback(completed, total)

    @staticmethod
    def _os_error(error: OSError, *, file_name: str, operation: str) -> PdfOperationError:
        code = PdfErrorCode.DISK_FULL if error.errno == errno.ENOSPC else PdfErrorCode.UNEXPECTED
        return PdfOperationError(code, file_name=file_name, operation=operation)
