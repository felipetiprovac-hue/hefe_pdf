from __future__ import annotations

import errno
import re
import tempfile
from collections.abc import Callable, Sequence
from contextlib import ExitStack, contextmanager
from pathlib import Path

from pypdf.errors import EmptyFileError, PdfReadError
from PySide6.QtCore import QMarginsF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (
    QImage,
    QImageReader,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QTransform,
)
from PySide6.QtPdf import QPdfDocument

from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.output_naming import build_output_stem
from hefe_pdf.services.pdf_document_service import PdfDocumentService
from hefe_pdf.utils.atomic_file import paths_refer_to_same_file, publish_atomic, temporary_sibling

ProgressCallback = Callable[[int, int], None]
CancellationCheck = Callable[[], bool]

_SUPPORTED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
_EDITOR_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}
_IMAGE_FORMAT_SUFFIX = {
    "png": ".png",
    "jpeg": ".jpg",
    "jpg": ".jpg",
}
_INVALID_STEM_PATTERN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


class PdfConversionService:
    """Convert between PDFs and images without importing Qt widgets."""

    def __init__(self, document_service: PdfDocumentService | None = None) -> None:
        self._document_service = document_service or PdfDocumentService()

    @classmethod
    def inspect_editor_image(cls, source: str | Path) -> tuple[int, int]:
        """Validate an editor image and return its decoded pixel dimensions."""

        source_path = Path(source)
        if source_path.suffix.lower() not in _EDITOR_IMAGE_SUFFIXES:
            raise PdfOperationError(
                PdfErrorCode.UNSUPPORTED_MEDIA,
                file_name=source_path.name,
                operation="insert_image",
            )
        if not source_path.exists() or not source_path.is_file():
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=source_path.name,
                operation="insert_image",
            )
        try:
            image = cls._load_image(source_path, operation="insert_image")
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.READ_PERMISSION,
                file_name=source_path.name,
                operation="insert_image",
            ) from error
        if image.width() < 1 or image.height() < 1:
            raise PdfOperationError(
                PdfErrorCode.UNSUPPORTED_MEDIA,
                file_name=source_path.name,
                operation="insert_image",
            )
        return image.width(), image.height()

    def images_to_pdf(
        self,
        sources: Sequence[str | Path],
        destination: str | Path,
        *,
        rotations: Sequence[int] | None = None,
        allow_replace: bool = False,
        progress_callback: ProgressCallback | None = None,
        is_cancelled: CancellationCheck | None = None,
    ) -> Path:
        operation = "images_to_pdf"
        normalized_sources = self._normalize_image_sources(sources)
        if not normalized_sources:
            raise ValueError("Selecione ao menos uma imagem para converter.")
        normalized_rotations = self._normalize_rotations(rotations, len(normalized_sources))

        destination_path = self._normalize_pdf_destination(destination)
        self._raise_if_cancelled(is_cancelled, operation=operation)
        self._validate_pdf_destination(
            normalized_sources,
            destination_path,
            allow_replace=allow_replace,
            operation=operation,
        )

        total = len(normalized_sources) + 2
        completed = 0
        self._report_progress(progress_callback, completed, total)

        try:
            with temporary_sibling(destination_path) as temporary_path:
                completed = self._write_images_temporary(
                    normalized_sources,
                    normalized_rotations,
                    temporary_path,
                    completed=completed,
                    total=total,
                    progress_callback=progress_callback,
                    is_cancelled=is_cancelled,
                    operation=operation,
                )
                self._raise_if_cancelled(is_cancelled, operation=operation)
                metadata = self._document_service.inspect(temporary_path)
                if metadata.page_count != len(normalized_sources):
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
        except (EmptyFileError, PdfReadError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=destination_path.name,
                operation=operation,
            ) from error

        self._report_progress(progress_callback, completed + 2, total)
        return destination_path

    def pdf_to_images(
        self,
        source: str | Path,
        destination_directory: str | Path,
        *,
        image_format: str = "png",
        page_numbers: Sequence[int] | None = None,
        rotations: Sequence[int] | None = None,
        output_stem: str | None = None,
        output_prefix: str = "",
        output_suffix: str = "",
        dpi: int = 144,
        progress_callback: ProgressCallback | None = None,
        is_cancelled: CancellationCheck | None = None,
    ) -> tuple[Path, ...]:
        operation = "pdf_to_images"
        source_path = Path(source)
        destination_dir = Path(destination_directory)
        normalized_format = self._normalize_image_format(image_format)
        base_stem = self._normalize_stem(
            source_path.stem if output_stem is None else output_stem,
        )
        normalized_stem = build_output_stem(
            base_stem,
            prefix=output_prefix,
            suffix=output_suffix,
        )
        self._raise_if_cancelled(is_cancelled, operation=operation)

        metadata = self._document_service.inspect(source_path)
        normalized_pages = self._normalize_page_numbers(
            page_numbers,
            metadata.page_count,
        )
        normalized_rotations = self._normalize_rotations(rotations, len(normalized_pages))
        output_paths = self._build_image_paths(
            destination_dir,
            normalized_stem,
            normalized_pages,
            normalized_format,
            metadata.page_count,
        )
        self._validate_image_outputs(destination_dir, output_paths, operation=operation)

        total = len(normalized_pages) + 2
        completed = 0
        self._report_progress(progress_callback, completed, total)

        document = QPdfDocument()
        published: list[Path] = []
        try:
            load_error = document.load(str(source_path))
            if (
                not self._qt_error_is_none(load_error)
                or document.status() != QPdfDocument.Status.Ready
            ):
                raise PdfOperationError(
                    PdfErrorCode.INVALID_PDF,
                    file_name=source_path.name,
                    operation=operation,
                )

            with ExitStack() as stack:
                temporary_paths = tuple(
                    stack.enter_context(self._temporary_image_sibling(destination))
                    for destination in output_paths
                )
                for index, (page_number, rotation, temporary_path) in enumerate(
                    zip(normalized_pages, normalized_rotations, temporary_paths, strict=True)
                ):
                    self._raise_if_cancelled(is_cancelled, operation=operation)
                    image = self._render_page(document, page_number, dpi=dpi)
                    if image.isNull():
                        raise PdfOperationError(
                            PdfErrorCode.INVALID_PDF,
                            file_name=source_path.name,
                            operation=operation,
                        )
                    if rotation:
                        image = image.transformed(QTransform().rotate(rotation))
                    if normalized_format == "jpeg":
                        image = self._flatten_for_jpeg(image)
                    if not image.save(str(temporary_path), normalized_format.upper()):
                        raise PdfOperationError(
                            PdfErrorCode.WRITE_PERMISSION,
                            file_name=temporary_path.name,
                            operation=operation,
                        )
                    completed = index + 1
                    self._report_progress(progress_callback, completed, total)

                self._raise_if_cancelled(is_cancelled, operation=operation)
                self._report_progress(progress_callback, completed + 1, total)
                for temporary_path, destination_path in zip(
                    temporary_paths,
                    output_paths,
                    strict=True,
                ):
                    publish_atomic(temporary_path, destination_path, allow_replace=False)
                    published.append(destination_path)
        except PdfOperationError:
            for published_path in reversed(published):
                published_path.unlink(missing_ok=True)
            raise
        except FileExistsError as error:
            for published_path in reversed(published):
                published_path.unlink(missing_ok=True)
            raise PdfOperationError(
                PdfErrorCode.DESTINATION_EXISTS,
                file_name=destination_dir.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            for published_path in reversed(published):
                published_path.unlink(missing_ok=True)
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_dir.name,
                operation=operation,
            ) from error
        except OSError as error:
            for published_path in reversed(published):
                published_path.unlink(missing_ok=True)
            raise self._os_error(
                error,
                file_name=destination_dir.name,
                operation=operation,
            ) from error
        except (EmptyFileError, PdfReadError, ValueError, TypeError) as error:
            for published_path in reversed(published):
                published_path.unlink(missing_ok=True)
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=source_path.name,
                operation=operation,
            ) from error
        finally:
            document.close()

        self._report_progress(progress_callback, completed + 2, total)
        return output_paths

    def _normalize_image_sources(self, sources: Sequence[str | Path]) -> tuple[Path, ...]:
        normalized: list[Path] = []
        for value in sources:
            path = Path(value)
            if path.suffix.lower() not in _SUPPORTED_IMAGE_SUFFIXES:
                raise PdfOperationError(
                    PdfErrorCode.UNSUPPORTED_MEDIA,
                    file_name=path.name,
                    operation="images_to_pdf",
                )
            if not path.exists() or not path.is_file():
                raise PdfOperationError(
                    PdfErrorCode.FILE_NOT_FOUND,
                    file_name=path.name,
                    operation="images_to_pdf",
                )
            normalized.append(path)
        return tuple(normalized)

    @staticmethod
    def _normalize_rotations(
        rotations: Sequence[int] | None,
        source_count: int,
    ) -> tuple[int, ...]:
        if rotations is None:
            return tuple(0 for _ in range(source_count))
        normalized = tuple(int(rotation) % 360 for rotation in rotations)
        if len(normalized) != source_count:
            raise ValueError("A lista de rotações deve ter o mesmo tamanho das imagens.")
        if any(rotation % 90 != 0 for rotation in normalized):
            raise ValueError("As rotações devem usar intervalos de 90 graus.")
        return normalized

    def _validate_pdf_destination(
        self,
        sources: Sequence[Path],
        destination: Path,
        *,
        allow_replace: bool,
        operation: str,
    ) -> None:
        if destination.suffix.lower() != ".pdf":
            destination = destination.with_suffix(".pdf")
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

    def _write_images_temporary(
        self,
        sources: Sequence[Path],
        rotations: Sequence[int],
        temporary: Path,
        *,
        completed: int,
        total: int,
        progress_callback: ProgressCallback | None,
        is_cancelled: CancellationCheck | None,
        operation: str,
    ) -> int:
        writer = QPdfWriter(str(temporary))
        writer.setResolution(144)
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        writer.setPageOrientation(QPageLayout.Orientation.Portrait)
        writer.setPageMargins(QMarginsF(0, 0, 0, 0))

        painter = QPainter(writer)
        if not painter.isActive():
            raise PdfOperationError(
                PdfErrorCode.UNEXPECTED,
                file_name=temporary.name,
                operation=operation,
            )

        try:
            for index, source in enumerate(sources):
                self._raise_if_cancelled(is_cancelled, operation=operation)
                image = self._load_image(source, operation=operation)
                rotation = rotations[index]
                if rotation:
                    image = image.transformed(QTransform().rotate(rotation))
                if index > 0:
                    writer.newPage()
                page_rect = writer.pageLayout().paintRectPixels(writer.resolution())
                painter.fillRect(page_rect, Qt.GlobalColor.white)
                scaled = image.scaled(
                    page_rect.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                target = self._centered_rect(page_rect, scaled.size())
                painter.drawImage(target, scaled)
                completed = index + 1
                self._report_progress(progress_callback, completed, total)
        finally:
            painter.end()

        return completed

    def _render_page(self, document: QPdfDocument, page_number: int, *, dpi: int) -> QImage:
        point_size = document.pagePointSize(page_number)
        if point_size.isEmpty() or dpi < 1:
            return QImage()
        target_size = QSize(
            max(1, round(point_size.width() * dpi / 72.0)),
            max(1, round(point_size.height() * dpi / 72.0)),
        )
        return document.render(page_number, target_size)

    @staticmethod
    def _load_image(source: Path, *, operation: str) -> QImage:
        reader = QImageReader(str(source))
        reader.setAutoTransform(True)
        image = reader.read()
        if image.isNull():
            raise PdfOperationError(
                PdfErrorCode.UNSUPPORTED_MEDIA,
                file_name=source.name,
                operation=operation,
            )
        return image

    @staticmethod
    def _flatten_for_jpeg(image: QImage) -> QImage:
        flattened = QImage(image.size(), QImage.Format.Format_RGB32)
        flattened.fill(Qt.GlobalColor.white)
        painter = QPainter(flattened)
        painter.drawImage(0, 0, image)
        painter.end()
        return flattened

    @staticmethod
    def _build_image_paths(
        destination_dir: Path,
        stem: str,
        pages: Sequence[int],
        image_format: str,
        page_count: int,
    ) -> tuple[Path, ...]:
        suffix = _IMAGE_FORMAT_SUFFIX[image_format]
        digits = max(3, len(str(page_count)))
        return tuple(
            destination_dir / f"{stem}_p{page_number + 1:0{digits}d}{suffix}"
            for page_number in pages
        )

    @staticmethod
    def _validate_image_outputs(
        destination_dir: Path,
        output_paths: Sequence[Path],
        *,
        operation: str,
    ) -> None:
        if len(set(output_paths)) != len(output_paths):
            raise ValueError("As páginas gerariam arquivos de saída com nomes repetidos.")
        if not destination_dir.exists() or not destination_dir.is_dir():
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_dir.name,
                operation=operation,
            )
        for destination in output_paths:
            if destination.exists():
                raise PdfOperationError(
                    PdfErrorCode.DESTINATION_EXISTS,
                    file_name=destination.name,
                    operation=operation,
                )

    @staticmethod
    def _normalize_image_format(image_format: str) -> str:
        normalized = str(image_format).strip().lower().lstrip(".")
        if normalized not in _IMAGE_FORMAT_SUFFIX:
            raise ValueError("Escolha PNG ou JPEG para exportar as imagens.")
        return "jpeg" if normalized == "jpg" else normalized

    @staticmethod
    def _normalize_stem(stem: str) -> str:
        sanitized = _INVALID_STEM_PATTERN.sub("_", str(stem)).strip(" .")
        return sanitized[:120] or "documento"

    @staticmethod
    def _normalize_page_numbers(
        page_numbers: Sequence[int] | None,
        page_count: int,
    ) -> tuple[int, ...]:
        if page_numbers is None:
            return tuple(range(page_count))
        normalized = tuple(int(page) for page in page_numbers)
        if not normalized:
            raise ValueError("Selecione ao menos uma página.")
        if len(set(normalized)) != len(normalized):
            raise ValueError("A seleção não pode repetir páginas.")
        if any(page < 0 or page >= page_count for page in normalized):
            raise ValueError("A seleção contém uma página fora do documento.")
        return normalized

    @staticmethod
    def _centered_rect(bounds: QRect, size: QSize) -> QRectF:
        x = bounds.x() + (bounds.width() - size.width()) / 2.0
        y = bounds.y() + (bounds.height() - size.height()) / 2.0
        return QRectF(x, y, float(size.width()), float(size.height()))

    @staticmethod
    def _normalize_pdf_destination(destination: str | Path) -> Path:
        path = Path(destination)
        return path if path.suffix.lower() == ".pdf" else path.with_suffix(".pdf")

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
            progress_callback(int(completed), int(total))

    @staticmethod
    def _os_error(error: OSError, *, file_name: str, operation: str) -> PdfOperationError:
        code = PdfErrorCode.DISK_FULL if error.errno == errno.ENOSPC else PdfErrorCode.UNEXPECTED
        return PdfOperationError(code, file_name=file_name, operation=operation)

    @staticmethod
    def _qt_error_is_none(error: object) -> bool:
        name = getattr(error, "name", str(error).rsplit(".", 1)[-1])
        return name in {"None_", "None", "NoError"}

    @contextmanager
    def _temporary_image_sibling(self, destination: Path):
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=".hefe-pdf-",
            suffix=destination.suffix,
            dir=destination.parent,
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)

        try:
            yield temporary_path
        finally:
            temporary_path.unlink(missing_ok=True)
