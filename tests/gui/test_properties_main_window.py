from pathlib import Path

from hefe_pdf.ui import main_window as main_window_module
from hefe_pdf.ui.main_window import MainWindow


def test_properties_dialog_receives_active_metadata_and_forwards_changes(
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
    assert window.properties_action.isEnabled()

    destination = tmp_path / "metadados.pdf"
    captured: dict[str, object] = {}

    class AcceptedPropertiesDialog:
        def __init__(self, *args, **kwargs) -> None:
            captured["kwargs"] = kwargs
            self.destination = destination
            self.title = "Novo título"
            self.author = "Equipe"
            self.subject = "Fechamento"
            self.keywords = "interno"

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
        "PropertiesDialog",
        AcceptedPropertiesDialog,
    )
    monkeypatch.setattr(window, "_begin_metadata_update", capture_begin)

    window.show_properties_dialog()

    assert captured["source"] == sample_pdf
    assert captured["destination"] == destination
    assert captured["title"] == "Novo título"
    assert captured["author"] == "Equipe"
    assert captured["subject"] == "Fechamento"
    assert captured["keywords"] == "interno"
    assert captured["expected_page_count"] == 3
    assert captured["allow_replace"] is False
    assert captured["continue_editing"] is False
    assert captured["save_suggestion"] == sample_pdf.with_name(f"{sample_pdf.stem}_metadados.pdf")
    assert captured["kwargs"]["source_name"] == sample_pdf.name
    assert captured["kwargs"]["page_count"] == 3
    assert captured["kwargs"]["title"] == "Documento sintético"
