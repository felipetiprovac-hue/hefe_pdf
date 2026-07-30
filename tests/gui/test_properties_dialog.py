from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from hefe_pdf.ui.dialogs.properties_dialog import PropertiesDialog


def test_properties_dialog_shows_properties_and_requires_metadata_change(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    dialog = PropertiesDialog(
        source_name="relatório.pdf",
        page_count=3,
        file_size=1536,
        pdf_version="PDF-1.7",
        creator="Sistema interno",
        producer="HEFE PDF",
        title="Título anterior",
        author="Autor anterior",
        subject="",
        keywords="mensal",
        initial_destination=tmp_path / "metadados.pdf",
    )
    qtbot.addWidget(dialog)

    assert not dialog.accept_button.isEnabled()
    assert any(label.text() == "1.5 KB" for label in dialog.findChildren(QLabel))

    dialog.title_edit.setText("Novo título")
    dialog.author_edit.clear()
    dialog.subject_edit.setText("Fechamento")
    dialog.keywords_edit.setText("mensal, interno")

    assert dialog.accept_button.isEnabled()
    assert dialog.title == "Novo título"
    assert dialog.author == ""
    assert dialog.subject == "Fechamento"
    assert dialog.keywords == "mensal, interno"
    assert dialog.destination == tmp_path / "metadados.pdf"

    qtbot.mouseClick(dialog.accept_button, Qt.MouseButton.LeftButton)
    assert dialog.result() == PropertiesDialog.DialogCode.Accepted
