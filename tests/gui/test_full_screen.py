from PySide6.QtGui import QKeySequence

from hefe_pdf.ui.main_window import MainWindow


def test_full_screen_toggles_with_f11_and_exits_with_escape(
    qtbot,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    assert not window.full_screen_action.isChecked()
    assert not window.exit_full_screen_action.isEnabled()
    assert QKeySequence("F11") in window.full_screen_action.shortcuts()
    assert QKeySequence("Esc") in window.exit_full_screen_action.shortcuts()

    window.full_screen_action.trigger()
    qtbot.waitUntil(window.isFullScreen, timeout=2_000)

    assert window.full_screen_action.isChecked()
    assert window.exit_full_screen_action.isEnabled()
    assert "tela cheia" in window.status_message.text().lower()

    window.exit_full_screen_action.trigger()
    qtbot.waitUntil(lambda: not window.isFullScreen(), timeout=2_000)

    assert not window.full_screen_action.isChecked()
    assert not window.exit_full_screen_action.isEnabled()
    assert "encerrado" in window.status_message.text().lower()


def test_full_screen_does_not_change_document_session(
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
    source = window.session.source_path
    selected = set(window.session.selected_pages)

    window.full_screen_action.trigger()
    qtbot.waitUntil(window.isFullScreen, timeout=2_000)
    window.exit_full_screen_action.trigger()
    qtbot.waitUntil(lambda: not window.isFullScreen(), timeout=2_000)

    assert window.session.source_path == source
    assert window.session.selected_pages == selected
    assert not window.session.is_dirty
