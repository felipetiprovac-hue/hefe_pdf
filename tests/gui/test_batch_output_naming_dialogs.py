from __future__ import annotations

from pathlib import Path

from hefe_pdf.ui.dialogs import PdfToImagesDialog, SplitPdfDialog


def test_split_dialog_validates_and_exposes_output_affixes(
    qtbot,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    dialog = SplitPdfDialog(
        page_count=3,
        source_name=sample_pdf.name,
        initial_directory=tmp_path,
    )
    qtbot.addWidget(dialog)

    dialog.prefix_edit.setText("cliente_")
    dialog.suffix_edit.setText("_final")

    assert dialog.output_prefix == "cliente_"
    assert dialog.output_suffix == "_final"
    assert dialog.accept_button.isEnabled()
    assert f"cliente_{sample_pdf.stem}_final" in dialog.summary_label.text()

    dialog.prefix_edit.setText("nome?")

    assert not dialog.accept_button.isEnabled()
    assert "caracteres inválidos" in dialog.validation_label.text()


def test_pdf_to_images_dialog_validates_and_exposes_output_affixes(
    qtbot,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    dialog = PdfToImagesDialog(initial_source=sample_pdf)
    qtbot.addWidget(dialog)
    dialog.destination_edit.setText(str(tmp_path))
    dialog._update_controls()

    dialog.prefix_edit.setText("web_")
    dialog.suffix_edit.setText("_mini")

    assert dialog.output_prefix == "web_"
    assert dialog.output_suffix == "_mini"
    assert dialog.accept_button.isEnabled()
    assert f"web_{sample_pdf.stem}_mini" in dialog.validation_label.text()

    dialog.suffix_edit.setText("inválido*")

    assert not dialog.accept_button.isEnabled()
    assert "caracteres inválidos" in dialog.validation_label.text()
