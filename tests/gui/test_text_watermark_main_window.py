from pathlib import Path

from hefe_pdf.ui import main_window as main_window_module
from hefe_pdf.ui.main_window import MainWindow


def test_reedit_watermark_uses_base_source_and_removal_restores_clean_doc(
    qtbot,
    monkeypatch,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    from hefe_pdf.models.watermark_config import TextWatermarkConfig

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(
        lambda: window.session.is_active and not window._is_busy,
        timeout=10_000,
    )

    modified_temp = tmp_path / "com_marca.pdf"
    modified_temp.write_bytes(sample_pdf.read_bytes())

    # Simulate a watermark that was already applied
    initial_config = TextWatermarkConfig(text="CONFIDENCIAL")
    window._watermark_config = initial_config
    window._watermark_base_source = sample_pdf
    window._active_preview_path = modified_temp

    captured: dict[str, object] = {}

    class EditDialog:
        def __init__(self, *args, **kwargs) -> None:
            captured["passed_config"] = kwargs.get("config")
            self.destination = tmp_path / "saida.pdf"
            self.watermark_text = "RASCUNHO"
            self.remove_requested = False

        def get_config(self) -> TextWatermarkConfig:
            return TextWatermarkConfig(text=self.watermark_text)

        @property
        def continue_editing(self) -> bool:
            return False

        def exec(self) -> int:
            return 1

    def capture_begin(
        source: Path,
        target: Path,
        text: str,
        *,
        allow_replace: bool,
        continue_editing: bool,
        save_suggestion: Path,
    ) -> None:
        captured["source"] = source
        captured["text"] = text

    monkeypatch.setattr(main_window_module, "TextWatermarkDialog", EditDialog)
    monkeypatch.setattr(window, "_begin_text_watermark", capture_begin)

    window.show_text_watermark_dialog()

    # Must pass initial config to dialog and use base_source as effective source
    assert captured["passed_config"] == initial_config
    assert captured["source"] == sample_pdf  # uses base source, not modified_temp
    assert captured["text"] == "RASCUNHO"

    # Test removal restores clean document
    class RemoveDialog:
        def __init__(self, *args, **kwargs) -> None:
            self.remove_requested = True

        def exec(self) -> int:
            return 1

    adopt_calls: list[Path] = []
    monkeypatch.setattr(main_window_module, "TextWatermarkDialog", RemoveDialog)
    monkeypatch.setattr(
        window,
        "_adopt_tool_result",
        lambda path, **kwargs: adopt_calls.append(path),
    )

    # Reset state after re-edit (simulate a pending watermark applied)
    window._watermark_config = TextWatermarkConfig(text="RASCUNHO")
    window._watermark_base_source = sample_pdf

    window.show_text_watermark_dialog()

    assert window._watermark_config is None
    assert window._watermark_base_source is None
    assert adopt_calls == [sample_pdf]


def test_watermark_state_cleared_on_document_close(
    qtbot,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    from hefe_pdf.models.watermark_config import TextWatermarkConfig

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(
        lambda: window.session.is_active and not window._is_busy,
        timeout=10_000,
    )

    window._watermark_config = TextWatermarkConfig(text="SIGILO")
    window._watermark_base_source = sample_pdf

    window.close_document()

    assert window._watermark_config is None
    assert window._watermark_base_source is None
