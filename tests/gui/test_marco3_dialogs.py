from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QScrollArea

from hefe_pdf.ui.dialogs import MergePdfDialog, SplitPdfDialog


def _copy_pdf(source: Path, destination: Path) -> Path:
    destination.write_bytes(source.read_bytes())
    return destination


def _global_rect(widget) -> QRect:  # type: ignore[no-untyped-def]
    return QRect(widget.mapToGlobal(QPoint(0, 0)), widget.size())


def test_merge_dialog_requires_two_pdfs_and_exposes_visual_order(
    qtbot,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    second = _copy_pdf(sample_pdf, tmp_path / "segundo arquivo.pdf")
    third = _copy_pdf(sample_pdf, tmp_path / "terceiro.pdf")
    dialog = MergePdfDialog(initial_paths=[sample_pdf])
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.paths == (sample_pdf,)
    assert not dialog.accept_button.isEnabled()
    assert "mais um" in dialog.validation_label.text().lower()

    dialog.add_paths([second, third])
    assert dialog.paths == (sample_pdf, second, third)
    assert dialog.accept_button.isEnabled()
    assert "3 arquivos" in dialog.validation_label.text()

    dialog.file_list.setCurrentRow(2)
    qtbot.mouseClick(dialog.move_up_button, Qt.MouseButton.LeftButton)
    assert dialog.ordered_paths == (sample_pdf, third, second)

    qtbot.mouseClick(dialog.remove_button, Qt.MouseButton.LeftButton)
    assert dialog.paths == (sample_pdf, second)


def test_merge_dialog_ignores_duplicates_and_non_pdf_items(
    qtbot,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    text_file = tmp_path / "notas.txt"
    text_file.write_text("conteúdo sintético", encoding="utf-8")
    dialog = MergePdfDialog()
    qtbot.addWidget(dialog)

    dialog.add_paths([sample_pdf, sample_pdf, text_file, tmp_path / "ausente.pdf"])

    assert dialog.paths == (sample_pdf,)
    assert "já estava" in dialog.validation_label.text()
    assert "não eram PDFs" in dialog.validation_label.text()
    assert not dialog.accept_button.isEnabled()


def test_merge_dialog_sorts_by_name_and_preserves_selected_file(
    qtbot,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    zeta = _copy_pdf(sample_pdf, tmp_path / "zeta.pdf")
    album = _copy_pdf(sample_pdf, tmp_path / "Álbum.pdf")
    beta = _copy_pdf(sample_pdf, tmp_path / "beta.pdf")
    dialog = MergePdfDialog(initial_paths=[zeta, album, beta])
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.file_list.setCurrentRow(0)

    qtbot.mouseClick(dialog.sort_ascending_button, Qt.MouseButton.LeftButton)

    assert dialog.paths == (album, beta, zeta)
    assert Path(str(dialog.file_list.currentItem().data(dialog.PATH_ROLE))) == zeta

    qtbot.mouseClick(dialog.sort_descending_button, Qt.MouseButton.LeftButton)

    assert dialog.paths == (zeta, beta, album)
    assert Path(str(dialog.file_list.currentItem().data(dialog.PATH_ROLE))) == zeta


def test_merge_dialog_accepts_only_a_complete_order(
    qtbot,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    second = _copy_pdf(sample_pdf, tmp_path / "segundo.pdf")
    dialog = MergePdfDialog(initial_paths=[sample_pdf, second])
    qtbot.addWidget(dialog)
    accepted = QSignalSpy(dialog.accepted)

    qtbot.mouseClick(dialog.accept_button, Qt.MouseButton.LeftButton)

    assert accepted.count() == 1
    assert dialog.result() == MergePdfDialog.DialogCode.Accepted


def test_merge_dialog_has_keyboard_alternatives_and_accessible_help(
    qtbot,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    dialog = MergePdfDialog(initial_paths=[sample_pdf])
    qtbot.addWidget(dialog)

    assert dialog.file_list.accessibleName() == "Arquivos na ordem de junção"
    assert not dialog.insert_separator_pages
    assert dialog.separator_checkbox.toolTip()
    assert dialog.separator_checkbox.accessibleDescription()

    qtbot.mouseClick(dialog.separator_checkbox, Qt.MouseButton.LeftButton)
    assert dialog.insert_separator_pages

    for button in (
        dialog.add_button,
        dialog.remove_button,
        dialog.move_up_button,
        dialog.move_down_button,
        dialog.sort_ascending_button,
        dialog.sort_descending_button,
    ):
        assert button.toolTip()
        assert button.accessibleDescription()


def test_merge_dialog_keeps_list_and_controls_separate_at_minimum_size(
    qtbot,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    dialog = MergePdfDialog(initial_paths=[sample_pdf])
    qtbot.addWidget(dialog)
    dialog.resize(dialog.minimumSize())
    dialog.show()
    qtbot.wait(50)

    assert not _global_rect(dialog.file_list).intersects(_global_rect(dialog.add_button))
    assert not _global_rect(dialog.file_list).intersects(_global_rect(dialog.remove_button))


def test_split_dialog_all_pages_and_selected_pages_expose_zero_based_groups(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    dialog = SplitPdfDialog(
        page_count=5,
        selected_pages=(1, 3),
        source_name="relatório.pdf",
        initial_directory=tmp_path,
    )
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.mode == SplitPdfDialog.MODE_SELECTED
    assert dialog.groups == ((1, 3),)
    assert dialog.directory == tmp_path
    assert dialog.accept_button.isEnabled()
    assert "1 arquivo" in dialog.summary_label.text()

    qtbot.mouseClick(dialog.all_pages_radio, Qt.MouseButton.LeftButton)

    assert dialog.mode == SplitPdfDialog.MODE_ALL
    assert dialog.groups == ((0,), (1,), (2,), (3,), (4,))
    assert "5 arquivos" in dialog.summary_label.text()


def test_split_dialog_parses_intervals_and_reports_inline_errors(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    dialog = SplitPdfDialog(page_count=10, initial_directory=tmp_path)
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.mouseClick(dialog.intervals_radio, Qt.MouseButton.LeftButton)

    dialog.interval_input.setText("1-3, 5, 8-10")
    assert dialog.groups == ((0, 1, 2), (4,), (7, 8, 9))
    assert dialog.accept_button.isEnabled()
    assert "3 arquivos" in dialog.summary_label.text()

    dialog.interval_input.setText("0, 3")
    assert dialog.groups == ()
    assert not dialog.accept_button.isEnabled()
    assert dialog.validation_label.text()
    assert dialog.interval_input.accessibleDescription()


def test_split_dialog_requires_existing_destination_and_disables_missing_selection(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    dialog = SplitPdfDialog(page_count=3)
    qtbot.addWidget(dialog)

    assert not dialog.selected_radio.isEnabled()
    assert not dialog.accept_button.isEnabled()
    assert "pasta" in dialog.validation_label.text().lower()

    dialog.set_directory(tmp_path / "pasta ausente")
    assert dialog.directory is None
    assert not dialog.accept_button.isEnabled()

    dialog.set_directory(tmp_path)
    assert dialog.directory == tmp_path
    assert dialog.accept_button.isEnabled()


def test_split_dialog_accepts_valid_configuration(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    dialog = SplitPdfDialog(page_count=3, initial_directory=tmp_path)
    qtbot.addWidget(dialog)
    accepted = QSignalSpy(dialog.accepted)

    qtbot.mouseClick(dialog.accept_button, Qt.MouseButton.LeftButton)

    assert accepted.count() == 1
    assert dialog.result() == SplitPdfDialog.DialogCode.Accepted


def test_split_dialog_keeps_content_scrollable_at_minimum_size(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    dialog = SplitPdfDialog(
        page_count=10,
        selected_pages=(1, 3, 5),
        initial_directory=tmp_path,
    )
    qtbot.addWidget(dialog)
    dialog.resize(dialog.minimumSize())
    dialog.show()
    qtbot.wait(50)
    scroll = dialog.findChild(QScrollArea, "dialogScroll")

    assert scroll is not None
    assert scroll.verticalScrollBar().maximum() > 0
    assert not _global_rect(dialog.interval_input).intersects(_global_rect(dialog.selected_radio))
    assert not _global_rect(dialog.button_box).intersects(_global_rect(scroll))
