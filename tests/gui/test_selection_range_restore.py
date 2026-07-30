from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QInputDialog, QMessageBox

from hefe_pdf.ui.main_window import MainWindow


def _wait_until_idle(qtbot, window: MainWindow) -> None:
    qtbot.waitUntil(lambda: not window._is_busy and not window._workers, timeout=10_000)


def test_select_page_range_uses_visible_one_based_numbers(
    qtbot,
    monkeypatch,
    sample_pdf: Path,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(lambda: window.session.is_active, timeout=10_000)
    _wait_until_idle(qtbot, window)
    monkeypatch.setattr(
        QInputDialog,
        "getText",
        staticmethod(lambda *_args, **_kwargs: ("1, 3", True)),
    )

    window.select_page_range_action.trigger()

    assert window.session.selected_pages == {0, 2}
    assert window.status_message.text() == "2 páginas selecionadas."


def test_invalid_page_range_preserves_selection_and_shows_simple_message(
    qtbot,
    monkeypatch,
    sample_pdf: Path,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(lambda: window.session.is_active, timeout=10_000)
    _wait_until_idle(qtbot, window)
    selected_before = set(window.session.selected_pages)
    warnings: list[tuple[str, str]] = []
    monkeypatch.setattr(
        QInputDialog,
        "getText",
        staticmethod(lambda *_args, **_kwargs: ("3-1", True)),
    )
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        staticmethod(lambda _parent, title, message: warnings.append((str(title), str(message)))),
    )

    window.select_page_range_action.trigger()

    assert window.session.selected_pages == selected_before
    assert warnings == [("Intervalo inválido", "O intervalo 3-1 está invertido.")]


def test_restore_deleted_pages_action_rebuilds_preview_and_supports_undo(
    qtbot,
    monkeypatch,
    sample_pdf: Path,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(lambda: window.session.is_active, timeout=10_000)
    _wait_until_idle(qtbot, window)
    monkeypatch.setattr(
        QMessageBox,
        "question",
        staticmethod(lambda *_args, **_kwargs: QMessageBox.StandardButton.Yes),
    )
    window._apply_page_selection({1})
    window.delete_selected_pages()
    _wait_until_idle(qtbot, window)

    assert window.session.page_order == [0, 2]
    assert window.restore_deleted_pages_action.isEnabled()

    window.restore_deleted_pages_action.trigger()
    _wait_until_idle(qtbot, window)

    assert window.session.page_order == [0, 2, 1]
    assert window.session.selected_pages == {2}
    assert not window.restore_deleted_pages_action.isEnabled()

    window.undo_action.trigger()
    _wait_until_idle(qtbot, window)

    assert window.session.page_order == [0, 2]
    assert window.restore_deleted_pages_action.isEnabled()
