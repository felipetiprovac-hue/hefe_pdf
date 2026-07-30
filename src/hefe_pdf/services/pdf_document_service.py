from __future__ import annotations

import errno
import os
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.errors import EmptyFileError, PdfReadError, WrongPasswordError

from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.utils.atomic_file import paths_refer_to_same_file, publish_atomic, temporary_sibling


@dataclass(frozen=True, slots=True)
class PdfMetadata:
    path: Path
    page_count: int
    title: str | None = None
    author: str | None = None
    subject: str | None = None
    keywords: str | None = None
    creator: str | None = None
    producer: str | None = None
    pdf_version: str = ""
    file_size: int = 0


class PdfDocumentService:
    """Structural PDF operations without any dependency on Qt widgets."""

    COPY_BUFFER_SIZE = 1024 * 1024

    def inspect(self, path: str | Path) -> PdfMetadata:
        source = Path(path)
        file_name = source.name

        if source.suffix.lower() != ".pdf":
            raise PdfOperationError(
                PdfErrorCode.UNSUPPORTED_EXTENSION,
                file_name=file_name,
                operation="open",
            )
        if not source.exists() or not source.is_file():
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=file_name,
                operation="open",
            )

        try:
            with source.open("rb") as stream:
                reader = PdfReader(stream, strict=False)
                if reader.is_encrypted:
                    raise PdfOperationError(
                        PdfErrorCode.PASSWORD_REQUIRED,
                        file_name=file_name,
                        operation="open",
                    )
                page_count = len(reader.pages)
                if page_count < 1:
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=file_name,
                        operation="open",
                    )
                title = self._safe_metadata_value(reader, "title")
                author = self._safe_metadata_value(reader, "author")
                subject = self._safe_metadata_value(reader, "subject")
                keywords = self._safe_metadata_value(reader, "keywords")
                creator = self._safe_metadata_value(reader, "creator")
                producer = self._safe_metadata_value(reader, "producer")
                pdf_version = str(reader.pdf_header).lstrip("%")
                file_size = source.stat().st_size
        except PdfOperationError:
            raise
        except FileNotFoundError as error:
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=file_name,
                operation="open",
            ) from error
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.READ_PERMISSION,
                file_name=file_name,
                operation="open",
            ) from error
        except WrongPasswordError as error:
            raise PdfOperationError(
                PdfErrorCode.WRONG_PASSWORD,
                file_name=file_name,
                operation="open",
            ) from error
        except (EmptyFileError, PdfReadError, OSError, ValueError, TypeError) as error:
            raise PdfOperationError(
                PdfErrorCode.INVALID_PDF,
                file_name=file_name,
                operation="open",
            ) from error

        return PdfMetadata(
            path=source,
            page_count=page_count,
            title=title,
            author=author,
            subject=subject,
            keywords=keywords,
            creator=creator,
            producer=producer,
            pdf_version=pdf_version,
            file_size=file_size,
        )

    def copy_as(
        self,
        source: str | Path,
        destination: str | Path,
        expected_page_count: int,
        *,
        allow_replace: bool = False,
    ) -> Path:
        source_path = Path(source)
        destination_path = Path(destination)

        if destination_path.suffix.lower() != ".pdf":
            destination_path = destination_path.with_suffix(".pdf")

        if paths_refer_to_same_file(source_path, destination_path):
            raise PdfOperationError(
                PdfErrorCode.ORIGINAL_OVERWRITE,
                file_name=source_path.name,
                operation="save",
            )
        if destination_path.exists() and not allow_replace:
            raise PdfOperationError(
                PdfErrorCode.DESTINATION_EXISTS,
                file_name=destination_path.name,
                operation="save",
            )
        if not destination_path.parent.exists() or not destination_path.parent.is_dir():
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_path.name,
                operation="save",
            )

        try:
            with temporary_sibling(destination_path) as temporary_path:
                self._copy_and_sync(source_path, temporary_path)
                metadata = self.inspect(temporary_path)
                if metadata.page_count != expected_page_count:
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=destination_path.name,
                        operation="save",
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
                operation="save",
            ) from error
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_path.name,
                operation="save",
            ) from error
        except OSError as error:
            code = (
                PdfErrorCode.DISK_FULL if error.errno == errno.ENOSPC else PdfErrorCode.UNEXPECTED
            )
            raise PdfOperationError(
                code,
                file_name=destination_path.name,
                operation="save",
            ) from error

        return destination_path

    def update_metadata(
        self,
        source: str | Path,
        destination: str | Path,
        expected_page_count: int,
        *,
        title: str,
        author: str,
        subject: str,
        keywords: str,
        allow_replace: bool = False,
    ) -> Path:
        """Publish a copy with standard metadata fields replaced atomically."""

        source_path = Path(source)
        destination_path = Path(destination)
        if destination_path.suffix.lower() != ".pdf":
            destination_path = destination_path.with_suffix(".pdf")
        if expected_page_count < 1:
            raise ValueError("O documento deve ter pelo menos uma pagina.")

        values = {
            "/Title": self._normalize_metadata_text(title),
            "/Author": self._normalize_metadata_text(author),
            "/Subject": self._normalize_metadata_text(subject),
            "/Keywords": self._normalize_metadata_text(keywords),
        }
        if paths_refer_to_same_file(source_path, destination_path):
            raise PdfOperationError(
                PdfErrorCode.ORIGINAL_OVERWRITE,
                file_name=source_path.name,
                operation="metadata",
            )
        if destination_path.exists() and not allow_replace:
            raise PdfOperationError(
                PdfErrorCode.DESTINATION_EXISTS,
                file_name=destination_path.name,
                operation="metadata",
            )
        if not destination_path.parent.is_dir():
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_path.name,
                operation="metadata",
            )

        try:
            with temporary_sibling(destination_path) as temporary_path:
                with (
                    source_path.open("rb") as source_stream,
                    temporary_path.open("wb") as destination_stream,
                ):
                    reader = PdfReader(source_stream, strict=False)
                    if reader.is_encrypted:
                        raise PdfOperationError(
                            PdfErrorCode.PASSWORD_REQUIRED,
                            file_name=source_path.name,
                            operation="metadata",
                        )
                    if len(reader.pages) != expected_page_count:
                        raise PdfOperationError(
                            PdfErrorCode.INVALID_PDF,
                            file_name=source_path.name,
                            operation="metadata",
                        )
                    writer = PdfWriter()
                    writer.clone_document_from_reader(reader)
                    writer.add_metadata(values)
                    writer.write(destination_stream)
                    destination_stream.flush()
                    os.fsync(destination_stream.fileno())

                metadata = self.inspect(temporary_path)
                if metadata.page_count != expected_page_count:
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=destination_path.name,
                        operation="metadata",
                    )
                actual_values = (
                    metadata.title or "",
                    metadata.author or "",
                    metadata.subject or "",
                    metadata.keywords or "",
                )
                if actual_values != tuple(values.values()):
                    raise PdfOperationError(
                        PdfErrorCode.INVALID_PDF,
                        file_name=destination_path.name,
                        operation="metadata",
                    )
                publish_atomic(
                    temporary_path,
                    destination_path,
                    allow_replace=allow_replace,
                )
        except PdfOperationError:
            raise
        except FileNotFoundError as error:
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=source_path.name,
                operation="metadata",
            ) from error
        except FileExistsError as error:
            raise PdfOperationError(
                PdfErrorCode.DESTINATION_EXISTS,
                file_name=destination_path.name,
                operation="metadata",
            ) from error
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination_path.name,
                operation="metadata",
            ) from error
        except WrongPasswordError as error:
            raise PdfOperationError(
                PdfErrorCode.WRONG_PASSWORD,
                file_name=source_path.name,
                operation="metadata",
            ) from error
        except (EmptyFileError, PdfReadError, OSError, ValueError, TypeError) as error:
            code = (
                PdfErrorCode.DISK_FULL
                if isinstance(error, OSError) and error.errno == errno.ENOSPC
                else PdfErrorCode.INVALID_PDF
            )
            raise PdfOperationError(
                code,
                file_name=destination_path.name,
                operation="metadata",
            ) from error

        return destination_path

    @staticmethod
    def _safe_metadata_value(reader: PdfReader, attribute: str) -> str | None:
        try:
            value = getattr(reader.metadata, attribute) if reader.metadata else None
        except (AttributeError, TypeError, ValueError):
            return None
        if value is None:
            return None
        cleaned = " ".join(str(value).split())
        return cleaned[:500] or None

    @staticmethod
    def _normalize_metadata_text(value: object) -> str:
        text = str(value).strip()
        if len(text) > 500:
            raise ValueError("Cada metadado deve ter no maximo 500 caracteres.")
        if any(ord(character) < 32 for character in text):
            raise ValueError("Os metadados nao podem conter caracteres de controle.")
        return text

    def _copy_and_sync(self, source: Path, destination: Path) -> None:
        try:
            with source.open("rb") as source_stream, destination.open("wb") as destination_stream:
                while chunk := source_stream.read(self.COPY_BUFFER_SIZE):
                    destination_stream.write(chunk)
                destination_stream.flush()
                os.fsync(destination_stream.fileno())
        except FileNotFoundError as error:
            raise PdfOperationError(
                PdfErrorCode.FILE_NOT_FOUND,
                file_name=source.name,
                operation="save",
            ) from error
        except PermissionError as error:
            raise PdfOperationError(
                PdfErrorCode.WRITE_PERMISSION,
                file_name=destination.name,
                operation="save",
            ) from error
