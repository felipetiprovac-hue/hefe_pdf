from __future__ import annotations

from PySide6.QtWidgets import QApplication

from hefe_pdf.resources.styles.theme import (
    COLORS,
    DARK_COLORS,
    LIGHT_COLORS,
    is_dark_theme_enabled,
)
from hefe_pdf.ui.main_window import MainWindow


def test_dark_theme_is_immediate_reversible_and_preserves_session(
    qtbot,
    sample_pdf,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(lambda: window.session.is_active, timeout=5000)
    original_path = window.session.source_path
    original_checkpoint = window.session.create_checkpoint()
    application = QApplication.instance()
    assert isinstance(application, QApplication)
    original_stylesheet = application.styleSheet()

    try:
        assert not window.dark_theme_action.isChecked()
        window.dark_theme_action.trigger()

        assert window.dark_theme_action.isChecked()
        assert is_dark_theme_enabled()
        assert COLORS == DARK_COLORS
        assert DARK_COLORS["background"] in application.styleSheet()
        assert window.session.source_path == original_path
        assert window.session.create_checkpoint() == original_checkpoint

        window.dark_theme_action.trigger()

        assert not window.dark_theme_action.isChecked()
        assert not is_dark_theme_enabled()
        assert COLORS == LIGHT_COLORS
        assert LIGHT_COLORS["background"] in application.styleSheet()
        assert window.session.source_path == original_path
        assert window.session.create_checkpoint() == original_checkpoint
    finally:
        window.dark_theme_action.setChecked(False)
        window.toggle_dark_theme(False)
        application.setStyleSheet(original_stylesheet)
