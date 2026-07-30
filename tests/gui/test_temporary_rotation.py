from hefe_pdf.ui.dialogs.temporary_rotation_dialog import TemporaryRotationDialog
from hefe_pdf.ui.main_window import MainWindow


def test_temporary_rotation_rotates_preview_without_changing_session(
    qtbot,
    sample_pdf,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(
        lambda: window.session.is_active and not window._is_busy,
        timeout=10_000,
    )
    initial_state = (
        tuple(window.session.page_order),
        dict(window.session.rotations),
        set(window.session.selected_pages),
        window.session.is_dirty,
    )
    dialog = TemporaryRotationDialog(window._document, 0, window)
    qtbot.addWidget(dialog)
    original_size = dialog.preview_label.pixmap().size()

    dialog.rotate_right()

    rotated_size = dialog.preview_label.pixmap().size()
    assert dialog.rotation == 90
    assert rotated_size.width() == original_size.height()
    assert rotated_size.height() == original_size.width()
    assert (
        tuple(window.session.page_order),
        dict(window.session.rotations),
        set(window.session.selected_pages),
        window.session.is_dirty,
    ) == initial_state
    assert not window.session.is_dirty

    dialog.rotate_left()
    assert dialog.rotation == 0
    assert not dialog.reset_button.isEnabled()


def test_main_window_opens_temporary_rotation_for_current_page(
    qtbot,
    monkeypatch,
    sample_pdf,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(
        lambda: window.session.is_active and not window._is_busy,
        timeout=10_000,
    )
    window.go_to_page(2)
    captured: dict[str, object] = {}

    class RotationDialog:
        def __init__(self, document, page_number, parent) -> None:
            captured["document"] = document
            captured["page_number"] = page_number
            captured["parent"] = parent

        def exec(self) -> int:
            captured["executed"] = True
            return 0

    monkeypatch.setattr(
        "hefe_pdf.ui.main_window.TemporaryRotationDialog",
        RotationDialog,
    )

    window.show_temporary_rotation_dialog()

    assert captured["document"] is window._document
    assert captured["page_number"] == 2
    assert captured["parent"] is window
    assert captured["executed"] is True
