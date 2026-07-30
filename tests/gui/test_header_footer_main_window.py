from pathlib import Path

from hefe_pdf.ui import main_window as main_window_module
from hefe_pdf.ui.main_window import MainWindow


def test_header_footer_dialog_forwards_all_options_to_worker(
    qtbot,
    monkeypatch,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(
        lambda: window.session.is_active and not window._is_busy,
        timeout=10_000,
    )
    assert window.header_footer_action.isEnabled()

    destination = tmp_path / "com cabecalho.pdf"
    captured: dict[str, object] = {}

    class AcceptedHeaderFooterDialog:
        def __init__(self, *args, **kwargs) -> None:
            captured["args"] = args
            captured["kwargs"] = kwargs
            self.destination = destination
            self.header_text = "Relatório mensal"
            self.footer_text = "Uso interno"
            self.header_alignment = "right"
            self.footer_alignment = "left"
            self.page_numbers = (0, 2)
            self.font_name = "Times-Roman"
            self.font_size = 14
            self.color = "#336699"

        def exec(self) -> int:
            return 1

    def capture_begin(
        source: Path,
        target: Path,
        **options: object,
    ) -> None:
        captured["source"] = source
        captured["destination"] = target
        captured.update(options)

    monkeypatch.setattr(
        main_window_module,
        "HeaderFooterDialog",
        AcceptedHeaderFooterDialog,
    )
    monkeypatch.setattr(window, "_begin_header_footer", capture_begin)

    window.show_header_footer_dialog()

    assert captured["source"] == sample_pdf
    assert captured["destination"] == destination
    assert captured["header_text"] == "Relatório mensal"
    assert captured["footer_text"] == "Uso interno"
    assert captured["header_alignment"] == "right"
    assert captured["footer_alignment"] == "left"
    assert captured["page_numbers"] == (0, 2)
    assert captured["font_name"] == "Times-Roman"
    assert captured["font_size"] == 14
    assert captured["color"] == "#336699"
    assert captured["allow_replace"] is False
    assert captured["continue_editing"] is False
    assert captured["save_suggestion"] == sample_pdf.with_name(
        f"{sample_pdf.stem}_cabecalho_rodape.pdf"
    )
    assert captured["kwargs"]["source_name"] == window.session.display_name
    assert captured["kwargs"]["page_count"] == window.session.page_count
