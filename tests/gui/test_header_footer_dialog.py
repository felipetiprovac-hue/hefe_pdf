from pathlib import Path

from PySide6.QtCore import Qt

from hefe_pdf.ui.dialogs.header_footer_dialog import HeaderFooterDialog


def test_header_footer_dialog_exposes_text_style_positions_and_scope(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    dialog = HeaderFooterDialog(
        source_name="relatório.pdf",
        page_count=6,
        initial_destination=tmp_path / "decorado.pdf",
    )
    qtbot.addWidget(dialog)

    assert not dialog.accept_button.isEnabled()
    assert not dialog.range_edit.isEnabled()
    assert "cabeçalho" in dialog.validation_label.text().lower()

    dialog.header_edit.setText("Relatório mensal")
    dialog.footer_edit.setText("Uso interno")
    dialog.header_alignment_combo.setCurrentIndex(2)
    dialog.footer_alignment_combo.setCurrentIndex(0)
    dialog.font_combo.setCurrentIndex(2)
    dialog.font_size_spin.setValue(14)
    dialog.color_edit.setText("#336699")
    dialog.scope_combo.setCurrentIndex(3)
    dialog.range_edit.setText("1-2, 5")

    assert dialog.accept_button.isEnabled()
    assert dialog.header_text == "Relatório mensal"
    assert dialog.footer_text == "Uso interno"
    assert dialog.header_alignment == "right"
    assert dialog.footer_alignment == "left"
    assert dialog.font_name == "Times-Roman"
    assert dialog.font_size == 14
    assert dialog.color == "#336699"
    assert dialog.page_numbers == (0, 1, 4)
    assert dialog.destination == tmp_path / "decorado.pdf"

    dialog.range_edit.setText("0, 8")
    assert dialog.page_numbers == ()
    assert not dialog.accept_button.isEnabled()

    dialog.range_edit.setText("2, 4")
    qtbot.mouseClick(dialog.accept_button, Qt.MouseButton.LeftButton)
    assert dialog.result() == HeaderFooterDialog.DialogCode.Accepted
