from pathlib import Path

from hefe_pdf.ui import main_window as main_window_module
from hefe_pdf.ui.main_window import MainWindow
from hefe_pdf.utils.paths import new_preview_path, remove_private_temp_file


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
            self.remove_requested = False

        def get_config(self) -> object:
            from hefe_pdf.models.header_footer_config import HeaderFooterConfig

            return HeaderFooterConfig(
                header_text=self.header_text,
                footer_text=self.footer_text,
                header_alignment=self.header_alignment,
                footer_alignment=self.footer_alignment,
                font_name=self.font_name,
                font_size=self.font_size,
                color=self.color,
            )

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


def test_reedit_header_footer_uses_base_source_and_removal_restores_clean_doc(
    qtbot,
    monkeypatch,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    from hefe_pdf.models.header_footer_config import HeaderFooterConfig

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(
        lambda: window.session.is_active and not window._is_busy,
        timeout=10_000,
    )

    modified_temp = tmp_path / "modificado.pdf"
    modified_temp.write_bytes(sample_pdf.read_bytes())

    # Simulate previously applied header/footer
    initial_config = HeaderFooterConfig(header_text="Cabeçalho 1", footer_text="Rodapé 1")
    window._header_footer_config = initial_config
    window._header_footer_base_source = sample_pdf
    window._active_preview_path = modified_temp

    captured: dict[str, object] = {}

    class EditDialog:
        def __init__(self, *args, **kwargs) -> None:
            captured["passed_config"] = kwargs.get("config")
            self.destination = tmp_path / "saida.pdf"
            self.header_text = "Cabeçalho 2"
            self.footer_text = "Rodapé 2"
            self.header_alignment = "center"
            self.footer_alignment = "center"
            self.page_numbers = (0, 1)
            self.font_name = "Helvetica"
            self.font_size = 10
            self.color = "#1A2430"
            self.remove_requested = False

        def get_config(self) -> HeaderFooterConfig:
            return HeaderFooterConfig(
                header_text=self.header_text,
                footer_text=self.footer_text,
            )

        def exec(self) -> int:
            return 1

    def capture_begin(source: Path, target: Path, **options: object) -> None:
        captured["source"] = source

    monkeypatch.setattr(main_window_module, "HeaderFooterDialog", EditDialog)
    monkeypatch.setattr(window, "_begin_header_footer", capture_begin)

    window.show_header_footer_dialog()

    # Must pass initial config to dialog and use base_source (sample_pdf) as effective source
    assert captured["passed_config"] == initial_config
    assert captured["source"] == sample_pdf

    # Test removal
    class RemoveDialog:
        def __init__(self, *args, **kwargs) -> None:
            self.remove_requested = True

        def exec(self) -> int:
            return 1

    adopt_calls: list[Path] = []
    monkeypatch.setattr(main_window_module, "HeaderFooterDialog", RemoveDialog)
    monkeypatch.setattr(
        window,
        "_adopt_tool_result",
        lambda path, **kwargs: adopt_calls.append(path),
    )

    window.show_header_footer_dialog()

    assert window._header_footer_config is None
    assert window._header_footer_base_source is None
    assert adopt_calls == [sample_pdf]


def test_reedit_header_footer_keeps_temporary_base_after_continue_editing(
    qtbot,
    monkeypatch,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    from hefe_pdf.models.header_footer_config import HeaderFooterConfig

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_pdf(sample_pdf)
    qtbot.waitUntil(
        lambda: window.session.is_active and not window._is_busy,
        timeout=10_000,
    )

    base_temp = new_preview_path()
    first_result = new_preview_path()
    created_paths = [base_temp, first_result]
    base_temp.write_bytes(sample_pdf.read_bytes())

    try:
        window._active_preview_path = base_temp
        window._header_footer_base_source = base_temp
        window._pending_header_footer_config = HeaderFooterConfig(header_text="Cabeçalho 1")

        window._begin_header_footer(
            base_temp,
            first_result,
            header_text="Cabeçalho 1",
            footer_text="",
            header_alignment="center",
            footer_alignment="center",
            page_numbers=tuple(range(window.session.page_count)),
            font_name="Helvetica",
            font_size=10,
            color="#1A2430",
            allow_replace=False,
            continue_editing=True,
            save_suggestion=tmp_path / "cabecalho.pdf",
        )
        qtbot.waitUntil(
            lambda: window.session.source_path == first_result and not window._is_busy,
            timeout=15_000,
        )

        assert base_temp.exists()
        assert window._header_footer_base_source == base_temp

        captured: dict[str, object] = {}

        class EditDialog:
            def __init__(self, *args, **kwargs) -> None:
                captured["passed_config"] = kwargs.get("config")
                self.destination = tmp_path / "saida.pdf"
                self.header_text = "Cabeçalho 2"
                self.footer_text = ""
                self.header_alignment = "center"
                self.footer_alignment = "center"
                self.page_numbers = tuple(range(window.session.page_count))
                self.font_name = "Helvetica"
                self.font_size = 10
                self.color = "#1A2430"
                self.remove_requested = False

            @property
            def continue_editing(self) -> bool:
                return True

            def get_config(self) -> HeaderFooterConfig:
                return HeaderFooterConfig(header_text=self.header_text)

            def exec(self) -> int:
                return 1

        def capture_begin(source: Path, target: Path, **options: object) -> None:
            captured["source"] = source
            captured["target"] = target

        monkeypatch.setattr(main_window_module, "HeaderFooterDialog", EditDialog)
        monkeypatch.setattr(window, "_begin_header_footer", capture_begin)

        window.show_header_footer_dialog()

        assert captured["passed_config"] == HeaderFooterConfig(header_text="Cabeçalho 1")
        assert captured["source"] == base_temp
        if isinstance(captured.get("target"), Path):
            created_paths.append(captured["target"])
    finally:
        window.session.is_dirty = False
        window.close()
        for path in created_paths:
            remove_private_temp_file(path)
