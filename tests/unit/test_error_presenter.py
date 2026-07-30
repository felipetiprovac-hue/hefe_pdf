from __future__ import annotations

from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.ui.error_presenter import ErrorPresenter


def test_all_user_visible_errors_have_simple_messages() -> None:
    for code in PdfErrorCode:
        if code == PdfErrorCode.USER_CANCELLED:
            continue
        title, message = ErrorPresenter.message_for(PdfOperationError(code))
        combined = f"{title} {message}".lower()

        assert title
        assert message
        assert "traceback" not in combined
        assert "exception" not in combined
