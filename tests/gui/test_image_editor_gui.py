from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QPoint, QRectF, QSizeF, Qt
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QFileDialog, QWidget

from hefe_pdf.models.visual_element import ImageElement
from hefe_pdf.services.errors import PdfErrorCode
from hefe_pdf.ui.editor_view import TextBoxEditorOverlay
from hefe_pdf.ui.error_presenter import ErrorPresenter
from hefe_pdf.ui.main_window import MainWindow


class _PageDocument:
    def pagePointSize(self, _page: int) -> QSizeF:  # noqa: N802
        return QSizeF(600, 800)

    def close(self) -> None:
        pass

    def deleteLater(self) -> None:  # noqa: N802
        pass


@pytest.mark.parametrize(
    ("suffix", "mode", "size"),
    [
        (".png", "RGBA", (240, 80)),
        (".jpg", "RGB", (80, 240)),
    ],
)
def test_main_window_adds_decoded_image_with_original_proportion(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    suffix: str,
    mode: str,
    size: tuple[int, int],
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.session.open_document(tmp_path / "ativo.pdf", page_count=1)
    window._set_document_active(True)
    window._document = _PageDocument()  # type: ignore[assignment]
    image = tmp_path / f"imagem{suffix}"
    color = (30, 90, 160, 100) if mode == "RGBA" else (30, 90, 160)
    Image.new(mode, size, color).save(image)
    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileName",
        lambda *_args, **_kwargs: (str(image), ""),
    )
    monkeypatch.setattr(window, "_apply_text_box_edit", lambda mutation, **_kwargs: mutation())

    window.add_visual_image()

    assert len(window.session.images) == 1
    element = window.session.images[0]
    expected_ratio = size[0] / size[1]
    displayed_ratio = (element.width * 600) / (element.height * 800)
    assert element.aspect_ratio == pytest.approx(expected_ratio)
    assert displayed_ratio == pytest.approx(expected_ratio)
    assert element.path == image
    window.session.is_dirty = False


def test_main_window_rejects_corrupt_image_before_changing_session(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.session.open_document(tmp_path / "ativo.pdf", page_count=1)
    window._set_document_active(True)
    corrupt = tmp_path / "corrompida.png"
    corrupt.write_bytes(b"invalida")
    shown: list[PdfErrorCode] = []
    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileName",
        lambda *_args, **_kwargs: (str(corrupt), ""),
    )
    monkeypatch.setattr(
        ErrorPresenter,
        "show",
        lambda _parent, error: shown.append(error.code),
    )

    window.add_visual_image()

    assert not window.session.images
    assert shown == [PdfErrorCode.UNSUPPORTED_MEDIA]
    assert not window.session.undo_stack


def test_image_overlay_resize_keeps_intrinsic_proportion_and_delete_works(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    image = ImageElement(
        element_id="img-1",
        source_page=0,
        path=Path("imagem.png"),
        x=0.2,
        y=0.2,
        width=0.3,
        height=0.15,
        aspect_ratio=2.0,
    )
    deleted = QSignalSpy(overlay.elementDeleted)
    overlay.show_elements(QSizeF(600, 800), (image,), image.element_id)
    page_rect = overlay._page_rect()
    overlay._box = QRectF(image.x, image.y, image.width, image.height)
    overlay._box_start = QRectF(overlay._box)

    overlay._resize_image_box(QPoint(90, 20), page_rect, image.aspect_ratio)

    resized = overlay.current_box()
    assert resized is not None
    displayed_ratio = (resized[2] * page_rect.width()) / (resized[3] * page_rect.height())
    assert displayed_ratio == pytest.approx(image.aspect_ratio)

    overlay.setFocus()
    qtbot.keyClick(overlay, Qt.Key.Key_Delete)
    assert deleted.count() == 1
    assert deleted.at(0)[0] == image.element_id
