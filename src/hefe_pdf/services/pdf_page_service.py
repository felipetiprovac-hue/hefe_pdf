from __future__ import annotations

import errno
import os
from collections.abc import Sequence
from io import BytesIO
from pathlib import Path
from typing import TypeVar

from pypdf import PdfReader, PdfWriter
from pypdf.errors import EmptyFileError, PdfReadError, WrongPasswordError
from reportlab.lib.colors import Color
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from hefe_pdf.models.visual_element import (
    FreehandElement,
    ImageElement,
    ShapeElement,
    TextBoxElement,
    VisualElement,
)
from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_document_service import PdfDocumentService
from hefe_pdf.utils.atomic_file import paths_refer_to_same_file, publish_atomic, temporary_sibling

_VisualT = TypeVar("_VisualT", bound=TextBoxElement | ImageElement | ShapeElement | FreehandElement)


class PdfPageService:
    """Write structural page edits without importing or presenting UI components."""

    def __init__(self, document_service: PdfDocumentService | None = None) -> None:
        self._document_service = document_service or PdfDocumentService()

    def write_pages(
        self,
        source: str | Path,
        destination: str | Path,
        page_order: list[int] | tuple[int, ...],
        rotations: dict[int, int],
        *,
        text_boxes: Sequence[TextBoxElement] = (),
        images: Sequence[ImageElement] = (),
        shapes: Sequence[ShapeElement] = (),
        freehand: Sequence[FreehandElement] = (),
        visual_order: Sequence[str] = (),
        allow_replace: bool = False,
        operation: str = "save",
    ) -> Path:
        source_path = Path(source)
        destination_path = Path(destination)
        normalized_order = [int(page) for page in page_order]
        normalized_rotations = {
            int(page): int(rotation) % 360
            for page, rotation in rotations.items()
            if int(rotation) % 360
        }

        if not normalized_order:
            raise ValueError("A saida deve conter pelo menos uma pagina.")
        if len(set(normalized_order)) != len(normalized_order):
            raise ValueError("A saida nao pode repetir paginas.")
        if any(rotation % 90 != 0 for rotation in normalized_rotations.values()):
            raise ValueError("As rotacoes devem usar intervalos de 90 graus.")
        if destination_path.suffix.lower() != ".pdf":
            destination_path = destination_path.with_suffix(".pdf")
        self._validate_destination(
            source_path,
            destination_path,
            allow_replace=allow_replace,
            operation=operation,
        )

        try:
            with temporary_sibling(destination_path) as temporary_path:
                self._write_temporary(
                    source_path,
                    temporary_path,
                    normalized_order,
                    normalized_rotations,
                    tuple(text_boxes),
                    tuple(images),
                    tuple(shapes),
                    tuple(freehand),
                    tuple(visual_order),
                    operation=operation,
                )
                metadata = self._document_service.inspect(temporary_path)
                if metadata.page_count != len(normalized_order):
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=destination_path.name,
                        operation=operation,
                    )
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
            code = (
                PdfErrorCode.DISK_FULL if error.errno == errno.ENOSPC else PdfErrorCode.UNEXPECTED
            )
            raise PdfOperationError(
                code,
                file_name=destination_path.name,
                operation=operation,
            ) from error

        return destination_path

    @staticmethod
    def _validate_destination(
        source: Path,
        destination: Path,
        *,
        allow_replace: bool,
        operation: str,
    ) -> None:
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

    @classmethod
    def _write_temporary(
        cls,
        source: Path,
        temporary: Path,
        page_order: list[int],
        rotations: dict[int, int],
        text_boxes: tuple[TextBoxElement, ...],
        images: tuple[ImageElement, ...],
        shapes: tuple[ShapeElement, ...],
        freehand: tuple[FreehandElement, ...],
        visual_order: tuple[str, ...],
        *,
        operation: str,
    ) -> None:
        try:
            with source.open("rb") as source_stream:
                reader = PdfReader(source_stream, strict=False)
                if reader.is_encrypted:
                    raise PdfOperationError(
                        PdfErrorCode.PASSWORD_REQUIRED,
                        file_name=source.name,
                        operation=operation,
                    )
                source_page_count = len(reader.pages)
                if any(not 0 <= page < source_page_count for page in page_order):
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=source.name,
                        operation=operation,
                    )

                writer = PdfWriter()
                text_boxes_by_page = cls._group_text_boxes(text_boxes)
                images_by_page = cls._group_visuals(images)
                shapes_by_page = cls._group_visuals(shapes)
                freehand_by_page = cls._group_visuals(freehand)
                for source_page in page_order:
                    writer.add_page(reader.pages[source_page])
                    rotation = rotations.get(source_page, 0)
                    if rotation:
                        output_page = writer.pages[-1]
                        output_page.rotation = (output_page.rotation + rotation) % 360
                    page_boxes = text_boxes_by_page.get(source_page, ())
                    page_images = images_by_page.get(source_page, ())
                    page_shapes = shapes_by_page.get(source_page, ())
                    page_freehand = freehand_by_page.get(source_page, ())
                    if page_boxes or page_images or page_shapes or page_freehand:
                        output_page = writer.pages[-1]
                        ordered = cls._ordered_visuals(
                            page_boxes, page_images, page_shapes, page_freehand, visual_order
                        )
                        batches = tuple((item,) for item in ordered) if visual_order else (ordered,)
                        for batch in batches:
                            overlay = cls._visual_overlay(
                                float(output_page.mediabox.width),
                                float(output_page.mediabox.height),
                                text_boxes=tuple(
                                    item for item in batch if isinstance(item, TextBoxElement)
                                ),
                                images=tuple(
                                    item for item in batch if isinstance(item, ImageElement)
                                ),
                                shapes=tuple(
                                    item for item in batch if isinstance(item, ShapeElement)
                                ),
                                freehand=tuple(
                                    item for item in batch if isinstance(item, FreehandElement)
                                ),
                                operation=operation,
                            )
                            output_page.merge_page(PdfReader(overlay, strict=False).pages[0])
                cls._copy_metadata(reader, writer)

                with temporary.open("wb") as destination_stream:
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
            raise PdfOperationError(
                PdfErrorCode.READ_PERMISSION,
                file_name=source.name,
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
    def _group_text_boxes(
        text_boxes: tuple[TextBoxElement, ...],
    ) -> dict[int, tuple[TextBoxElement, ...]]:
        grouped: dict[int, list[TextBoxElement]] = {}
        for element in text_boxes:
            grouped.setdefault(element.source_page, []).append(element)
        return {page: tuple(elements) for page, elements in grouped.items()}

    @staticmethod
    def _group_visuals(
        elements: tuple[_VisualT, ...],
    ) -> dict[int, tuple[_VisualT, ...]]:
        grouped: dict[int, list[_VisualT]] = {}
        for element in elements:
            grouped.setdefault(element.source_page, []).append(element)
        return {page: tuple(page_elements) for page, page_elements in grouped.items()}

    @staticmethod
    def _ordered_visuals(
        text_boxes: tuple[TextBoxElement, ...],
        images: tuple[ImageElement, ...],
        shapes: tuple[ShapeElement, ...],
        freehand: tuple[FreehandElement, ...],
        visual_order: tuple[str, ...],
    ) -> tuple[VisualElement, ...]:
        elements: tuple[VisualElement, ...] = (*images, *shapes, *freehand, *text_boxes)
        if not visual_order:
            return elements
        by_id = {element.element_id: element for element in elements}
        ordered = [by_id[element_id] for element_id in visual_order if element_id in by_id]
        included = {element.element_id for element in ordered}
        ordered.extend(element for element in elements if element.element_id not in included)
        return tuple(ordered)

    @staticmethod
    def _visual_overlay(
        width: float,
        height: float,
        *,
        text_boxes: tuple[TextBoxElement, ...],
        images: tuple[ImageElement, ...],
        shapes: tuple[ShapeElement, ...],
        freehand: tuple[FreehandElement, ...],
        operation: str,
    ) -> BytesIO:
        buffer = BytesIO()
        canvas = Canvas(buffer, pagesize=(width, height), pageCompression=1)
        for element in images:
            cls_x = element.x * width
            cls_width = element.width * width
            cls_height = element.height * height
            cls_y = height - (element.y * height) - cls_height
            image_reader = PdfPageService._visual_image_reader(element, operation=operation)
            canvas.drawImage(
                image_reader,
                cls_x,
                cls_y,
                width=cls_width,
                height=cls_height,
                preserveAspectRatio=True,
                mask="auto",
            )
        for element in shapes:
            box_x = element.x * width
            box_width = element.width * width
            box_height = element.height * height
            box_y = height - (element.y * height) - box_height
            color = PdfPageService._reportlab_color(element.color)
            closed_shape_fill = 1 if element.filled else 0
            canvas.saveState()
            canvas.setStrokeColor(color)
            canvas.setFillColor(color)
            canvas.setLineWidth(element.stroke_width)
            if element.kind == "highlight":
                canvas.setFillColor(Color(color.red, color.green, color.blue, alpha=0.35))
                canvas.rect(box_x, box_y, box_width, box_height, stroke=0, fill=1)
            elif element.kind == "ellipse":
                canvas.ellipse(
                    box_x,
                    box_y,
                    box_x + box_width,
                    box_y + box_height,
                    stroke=1,
                    fill=closed_shape_fill,
                )
            elif element.kind == "triangle":
                path = canvas.beginPath()
                path.moveTo(box_x + box_width / 2, box_y + box_height)
                path.lineTo(box_x + box_width, box_y)
                path.lineTo(box_x, box_y)
                path.close()
                canvas.drawPath(path, stroke=1, fill=closed_shape_fill)
            elif element.kind == "diamond":
                path = canvas.beginPath()
                path.moveTo(box_x + box_width / 2, box_y + box_height)
                path.lineTo(box_x + box_width, box_y + box_height / 2)
                path.lineTo(box_x + box_width / 2, box_y)
                path.lineTo(box_x, box_y + box_height / 2)
                path.close()
                canvas.drawPath(path, stroke=1, fill=closed_shape_fill)
            elif element.kind == "line":
                canvas.line(box_x, box_y + box_height, box_x + box_width, box_y)
            elif element.kind == "arrow":
                end_x = box_x + box_width
                end_y = box_y
                canvas.line(box_x, box_y + box_height, end_x, end_y)
                canvas.line(end_x, end_y, end_x - box_width * 0.24, end_y)
                canvas.line(end_x, end_y, end_x, end_y + box_height * 0.45)
            else:
                canvas.roundRect(
                    box_x,
                    box_y,
                    box_width,
                    box_height,
                    3,
                    stroke=1,
                    fill=closed_shape_fill,
                )
            canvas.restoreState()
        for element in freehand:
            if len(element.points) < 2:
                continue
            color = PdfPageService._reportlab_color(element.color)
            canvas.saveState()
            canvas.setStrokeColor(color)
            canvas.setLineWidth(element.stroke_width)
            path = canvas.beginPath()
            first_x, first_y = element.points[0]
            path.moveTo(first_x * width, height - (first_y * height))
            for point_x, point_y in element.points[1:]:
                path.lineTo(point_x * width, height - (point_y * height))
            canvas.drawPath(path, stroke=1, fill=0)
            canvas.restoreState()
        for element in text_boxes:
            box_x = element.x * width
            box_width = element.width * width
            box_height = element.height * height
            box_y = height - (element.y * height) - box_height
            color = PdfPageService._reportlab_color(element.color)
            padding = max(4.0, element.font_size * 0.35)

            canvas.saveState()
            canvas.setFillColor(color)
            canvas.setFont("Helvetica", element.font_size)
            text_object = canvas.beginText()
            line_height = element.font_size * 1.22
            text_width_limit = max(1.0, box_width - (padding * 2))
            lines = PdfPageService._wrap_text(
                element.text,
                text_width_limit,
                element.font_size,
            )
            current_y = box_y + box_height - padding - element.font_size
            for line in lines:
                if current_y < box_y + padding:
                    break
                text_width = canvas.stringWidth(line, "Helvetica", element.font_size)
                if element.alignment == "center":
                    line_x = box_x + max(padding, (box_width - text_width) / 2)
                elif element.alignment == "right":
                    line_x = box_x + max(padding, box_width - padding - text_width)
                else:
                    line_x = box_x + padding
                text_object.setTextOrigin(line_x, current_y)
                text_object.textLine(line)
                current_y -= line_height
            canvas.drawText(text_object)
            canvas.restoreState()
        canvas.save()
        buffer.seek(0)
        return buffer

    @staticmethod
    def _visual_image_reader(
        element: ImageElement,
        *,
        operation: str,
    ) -> ImageReader:
        source = element.path
        if not source.exists() or not source.is_file():
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=source.name,
                operation=operation,
            )
        if source.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            raise PdfOperationError(
                PdfErrorCode.UNSUPPORTED_MEDIA,
                file_name=source.name,
                operation=operation,
            )
        try:
            reader = ImageReader(str(source))
            width, height = reader.getSize()
        except FileNotFoundError as error:
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=source.name,
                operation=operation,
            ) from error
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.READ_PERMISSION,
                file_name=source.name,
                operation=operation,
            ) from error
        except OSError as error:
            raise PdfOperationError(
                PdfErrorCode.UNSUPPORTED_MEDIA,
                file_name=source.name,
                operation=operation,
            ) from error
        if width < 1 or height < 1:
            raise PdfOperationError(
                PdfErrorCode.UNSUPPORTED_MEDIA,
                file_name=source.name,
                operation=operation,
            )
        return reader

    @staticmethod
    def _wrap_text(text: str, width: float, font_size: int) -> list[str]:
        average_character_width = max(1, font_size * 0.55)
        max_characters = max(1, int(width / average_character_width))
        lines: list[str] = []
        for raw_line in text.splitlines() or [text]:
            words = raw_line.split()
            if not words:
                lines.append("")
                continue
            chunks = [
                word[index : index + max_characters]
                for word in words
                for index in range(0, len(word), max_characters)
            ]
            line = chunks[0]
            for word in chunks[1:]:
                candidate = f"{line} {word}"
                if len(candidate) <= max_characters:
                    line = candidate
                else:
                    lines.append(line)
                    line = word
            lines.append(line)
        return lines

    @staticmethod
    def _reportlab_color(value: str) -> Color:
        normalized = str(value).strip().lstrip("#")
        if len(normalized) != 6:
            return Color(0.1, 0.14, 0.19)
        try:
            red = int(normalized[0:2], 16) / 255
            green = int(normalized[2:4], 16) / 255
            blue = int(normalized[4:6], 16) / 255
        except ValueError:
            return Color(0.1, 0.14, 0.19)
        return Color(red, green, blue)
