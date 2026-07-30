from __future__ import annotations

from enum import Enum


class PdfErrorCode(str, Enum):
    FILE_NOT_FOUND = "file_not_found"
    UNSUPPORTED_EXTENSION = "unsupported_extension"
    UNSUPPORTED_MEDIA = "unsupported_media"
    INVALID_PDF = "invalid_pdf"
    PASSWORD_REQUIRED = "password_required"
    WRONG_PASSWORD = "wrong_password"
    UNSUPPORTED_SECURITY = "unsupported_security"
    READ_PERMISSION = "read_permission"
    WRITE_PERMISSION = "write_permission"
    DISK_FULL = "disk_full"
    DESTINATION_EXISTS = "destination_exists"
    ORIGINAL_OVERWRITE = "original_overwrite"
    PARTIAL_OUTPUT = "partial_output"
    VIRTUAL_PRINTER_UNAVAILABLE = "virtual_printer_unavailable"
    PRINT_FAILED = "print_failed"
    USER_CANCELLED = "user_cancelled"
    UNEXPECTED = "unexpected"


class PdfOperationError(Exception):
    """Sanitized error safe to pass from services to the presentation layer."""

    def __init__(
        self,
        code: PdfErrorCode,
        *,
        file_name: str = "",
        operation: str = "pdf",
    ) -> None:
        self.code = code
        self.file_name = file_name
        self.operation = operation
        super().__init__(code.value)
