from __future__ import annotations

from hefe_pdf.ui.dialogs.page_numbering_dialog import PageNumberingDialog


def test_page_numbering_style_controls_validate_and_expose_values(qtbot, tmp_path) -> None:
    dialog = PageNumberingDialog(
        source_name="documento.pdf",
        page_count=3,
        initial_destination=tmp_path / "numerado.pdf",
    )
    qtbot.addWidget(dialog)

    dialog.font_size_spin.setValue(18)
    dialog.color_edit.setText("#cc2233")
    dialog.opacity_spin.setValue(55)

    assert dialog.font_size == 18
    assert dialog.color == "#CC2233"
    assert dialog.opacity == 0.55
    assert dialog.accept_button.isEnabled()

    dialog.color_edit.setText("vermelho")
    assert not dialog.accept_button.isEnabled()
    assert "formato #RRGGBB" in dialog.validation_label.text()
