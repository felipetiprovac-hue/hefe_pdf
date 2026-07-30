from PySide6.QtGui import QKeySequence

from hefe_pdf.ui.main_window import MainWindow


def _open_and_wait(qtbot, window: MainWindow, sample_pdf) -> None:  # type: ignore[no-untyped-def]
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(
        lambda: window.session.is_active and not window._is_busy,
        timeout=10_000,
    )


def test_navigation_history_moves_back_forward_and_clears_forward_branch(
    qtbot,
    sample_pdf,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    _open_and_wait(qtbot, window, sample_pdf)
    navigator = window.editor_view.pdf_view.pageNavigator()

    assert not window.navigation_back_action.isEnabled()
    assert not window.navigation_forward_action.isEnabled()
    assert QKeySequence("Alt+Left") in window.navigation_back_action.shortcuts()
    assert QKeySequence("Alt+Right") in window.navigation_forward_action.shortcuts()

    window.go_to_page(1)
    window.go_to_page(2)
    assert navigator.currentPage() == 2
    assert window.navigation_back_action.isEnabled()

    window.navigation_back_action.trigger()
    assert navigator.currentPage() == 1
    window.navigation_back_action.trigger()
    assert navigator.currentPage() == 0
    assert not window.navigation_back_action.isEnabled()
    assert window.navigation_forward_action.isEnabled()

    window.navigation_forward_action.trigger()
    assert navigator.currentPage() == 1
    window.go_to_page(2)

    assert navigator.currentPage() == 2
    assert not window.navigation_forward_action.isEnabled()


def test_navigation_history_resets_when_document_closes(
    qtbot,
    sample_pdf,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    _open_and_wait(qtbot, window, sample_pdf)
    window.go_to_page(2)
    assert window.navigation_back_action.isEnabled()

    window.close_document()

    assert not window.navigation_back_action.isEnabled()
    assert not window.navigation_forward_action.isEnabled()
