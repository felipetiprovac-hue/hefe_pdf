from pathlib import Path

from PySide6.QtCore import Qt

from hefe_pdf.models.watermark_config import TextWatermarkConfig
from hefe_pdf.ui.dialogs.text_watermark_dialog import TextWatermarkDialog


def test_text_watermark_dialog_prefills_from_config_and_supports_removal(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    config = TextWatermarkConfig(text="CONFIDENCIAL")
    dialog = TextWatermarkDialog(
        source_name="relatorio.pdf",
        initial_destination=tmp_path / "com_marca.pdf",
        config=config,
    )
    qtbot.addWidget(dialog)

    assert dialog.watermark_text == "CONFIDENCIAL"
    assert dialog.text_edit.text() == "CONFIDENCIAL"
    assert hasattr(dialog, "remove_button")
    assert not dialog.remove_requested

    qtbot.mouseClick(dialog.remove_button, Qt.MouseButton.LeftButton)
    assert dialog.result() == TextWatermarkDialog.DialogCode.Accepted
    assert dialog.remove_requested


def test_text_watermark_dialog_no_remove_button_when_no_config(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    dialog = TextWatermarkDialog(
        source_name="novo.pdf",
        initial_destination=tmp_path / "com_marca.pdf",
    )
    qtbot.addWidget(dialog)

    assert not hasattr(dialog, "remove_button")
    assert not dialog.remove_requested


def test_text_watermark_dialog_get_config_returns_current_text(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    config = TextWatermarkConfig(text="RASCUNHO")
    dialog = TextWatermarkDialog(
        source_name="doc.pdf",
        initial_destination=tmp_path / "saida.pdf",
        config=config,
    )
    qtbot.addWidget(dialog)

    dialog.text_edit.setText("NOVO TEXTO")
    result = dialog.get_config()
    assert isinstance(result, TextWatermarkConfig)
    assert result.text == "NOVO TEXTO"
    assert result.has_content
