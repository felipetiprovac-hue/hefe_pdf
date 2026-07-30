from __future__ import annotations

from hefe_pdf.ui.dialogs.page_numbering_dialog import PageNumberingDialog


def test_page_numbering_scope_supports_even_odd_and_custom_ranges(qtbot, tmp_path) -> None:
    dialog = PageNumberingDialog(
        source_name="documento.pdf",
        page_count=6,
        initial_destination=tmp_path / "numerado.pdf",
    )
    qtbot.addWidget(dialog)

    dialog.scope_combo.setCurrentIndex(dialog.scope_combo.findData("even"))
    assert dialog.page_numbers == (1, 3, 5)

    dialog.scope_combo.setCurrentIndex(dialog.scope_combo.findData("odd"))
    assert dialog.page_numbers == (0, 2, 4)

    dialog.scope_combo.setCurrentIndex(dialog.scope_combo.findData("custom"))
    dialog.range_edit.setText("1-2, 5")
    assert dialog.page_numbers == (0, 1, 4)
    assert dialog.accept_button.isEnabled()

    dialog.range_edit.setText("7")
    assert dialog.page_numbers == ()
    assert not dialog.accept_button.isEnabled()
