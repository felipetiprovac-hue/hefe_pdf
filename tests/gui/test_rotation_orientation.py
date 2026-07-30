from pathlib import Path

from pypdf import PdfReader

from hefe_pdf.ui.main_window import MainWindow


def _open_and_wait(qtbot, window: MainWindow, path: Path) -> None:  # type: ignore[no-untyped-def]
    window.open_pdf(path)
    qtbot.waitUntil(
        lambda: window.session.is_active and not window._is_busy,
        timeout=10_000,
    )


def test_rotate_180_materializes_preview_and_supports_undo(
    qtbot,
    monkeypatch,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    monkeypatch.setattr(window, "_confirm_close_dirty", lambda: True)
    window.show()
    _open_and_wait(qtbot, window, sample_pdf)
    window._apply_page_selection({1})

    window.rotate_180_action.trigger()
    qtbot.waitUntil(lambda: not window._is_busy, timeout=10_000)

    preview_path = window._active_preview_path
    assert preview_path is not None
    assert window.session.rotations == {1: 180}
    assert PdfReader(preview_path).pages[1].rotation == 180

    window.undo()
    qtbot.waitUntil(lambda: not window._is_busy, timeout=10_000)

    assert window.session.rotations == {}
