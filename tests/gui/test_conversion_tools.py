from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtWidgets import QFileDialog

from hefe_pdf.ui import main_window as main_window_module
from hefe_pdf.ui.dialogs import ImagesToPdfDialog, PdfToImagesDialog
from hefe_pdf.ui.main_window import MainWindow


def create_image(path: Path, size: tuple[int, int], color: str) -> Path:
    image = Image.new("RGB", size, color)
    image.save(path)
    return path


def test_conversion_actions_are_visible_from_the_ribbon(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    assert window.ribbon_tabs.count() == 6
    assert window.ribbon_tabs.tabText(2) == "Editar"
    assert window.ribbon_tabs.tabText(4) == "Converter"
    assert window.ribbon_tabs.tabText(5) == "Ferramentas"
    assert window.images_to_pdf_action.isEnabled()
    assert window.pdf_to_images_action.isEnabled()
    assert not window.text_watermark_action.isEnabled()
    assert not window.page_numbers_action.isEnabled()
    assert not window.header_footer_action.isEnabled()
    assert not window.compress_pdf_action.isEnabled()


def test_images_to_pdf_dialog_uses_selected_files_rotation_and_destination(
    qtbot,  # type: ignore[no-untyped-def]
    monkeypatch,
    tmp_path: Path,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    first = create_image(tmp_path / "primeira.png", (120, 80), "red")
    second = create_image(tmp_path / "segunda.jpg", (80, 120), "blue")
    destination = tmp_path / "resultado.pdf"

    class AcceptedImagesDialog:
        def __init__(self, *args, **kwargs) -> None:
            self._accepted = True
            self.ordered_paths = (first, second)
            self.rotations = (90, 270)
            self.destination = destination

        def exec(self) -> int:
            return 1

    monkeypatch.setattr(main_window_module, "ImagesToPdfDialog", AcceptedImagesDialog)

    captured: dict[str, object] = {}

    def capture_begin_images_to_pdf(
        sources: tuple[Path, ...],
        target: Path,
        *,
        rotations: tuple[int, ...],
        allow_replace: bool,
    ) -> None:
        captured["sources"] = sources
        captured["destination"] = target
        captured["rotations"] = rotations
        captured["allow_replace"] = allow_replace

    monkeypatch.setattr(window, "_begin_images_to_pdf", capture_begin_images_to_pdf)

    window.show_images_to_pdf_dialog()

    assert captured["sources"] == (first, second)
    assert captured["destination"] == destination
    assert captured["rotations"] == (90, 270)
    assert captured["allow_replace"] is False


def test_images_to_pdf_dialog_rotates_selected_item(
    qtbot,  # type: ignore[no-untyped-def]
    tmp_path: Path,
) -> None:
    first = create_image(tmp_path / "primeira.png", (120, 80), "red")
    second = create_image(tmp_path / "segunda.jpg", (80, 120), "blue")

    dialog = ImagesToPdfDialog(initial_paths=[first, second])
    qtbot.addWidget(dialog)

    assert not dialog.file_list.item(0).icon().isNull()
    dialog.file_list.setCurrentRow(0)
    dialog.rotate_selected_right()

    assert dialog.rotations == (90, 0)
    assert dialog.ordered_paths == (first, second)


def test_pdf_to_images_dialog_uses_active_document_and_format(
    qtbot,  # type: ignore[no-untyped-def]
    monkeypatch,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    window.open_pdf(sample_pdf)
    qtbot.waitUntil(lambda: window.session.is_active and not window._opening, timeout=10_000)
    qtbot.waitUntil(lambda: not window._is_busy, timeout=10_000)

    captured: dict[str, object] = {}

    class AcceptedPdfDialog:
        def __init__(self, *args, **kwargs) -> None:
            captured["args"] = args
            captured["kwargs"] = kwargs
            self.source_path = sample_pdf
            self.ordered_pages = (2, 0, 1)
            self.rotations = (180, 0, 90)
            self.destination_directory = tmp_path / "imagens"
            self.image_format = "jpeg"
            self.output_prefix = "cliente_"
            self.output_suffix = "_web"

        def exec(self) -> int:
            return 1

    def capture_begin_pdf_to_images(
        source: Path,
        target: Path,
        *,
        page_numbers: tuple[int, ...],
        rotations: tuple[int, ...],
        image_format: str,
        output_prefix: str,
        output_suffix: str,
    ) -> None:
        captured["source"] = source
        captured["destination"] = target
        captured["page_numbers"] = page_numbers
        captured["rotations"] = rotations
        captured["image_format"] = image_format
        captured["output_prefix"] = output_prefix
        captured["output_suffix"] = output_suffix

    monkeypatch.setattr(main_window_module, "PdfToImagesDialog", AcceptedPdfDialog)
    monkeypatch.setattr(window, "_begin_pdf_to_images", capture_begin_pdf_to_images)

    window.show_pdf_to_images_dialog()

    assert captured["source"] == sample_pdf
    assert captured["destination"] == tmp_path / "imagens"
    assert captured["page_numbers"] == (2, 0, 1)
    assert captured["rotations"] == (180, 0, 90)
    assert captured["image_format"] == "jpeg"
    assert captured["output_prefix"] == "cliente_"
    assert captured["output_suffix"] == "_web"
    assert captured["kwargs"]["initial_source"] == sample_pdf


def test_pdf_to_images_dialog_opens_without_file_picker_when_no_document_is_open(
    qtbot,  # type: ignore[no-untyped-def]
    monkeypatch,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    captured: dict[str, object] = {}

    class EmptyPdfDialog:
        def __init__(self, *args, **kwargs) -> None:
            captured["args"] = args
            captured["kwargs"] = kwargs
            self.source_path = None
            self.ordered_pages = ()
            self.rotations = ()
            self.destination_directory = None
            self.image_format = "png"

        def exec(self) -> int:
            return 0

    def fail_if_called(*args, **kwargs) -> str:
        raise AssertionError("O seletor de arquivos não deve abrir antes do diálogo.")

    monkeypatch.setattr(main_window_module, "PdfToImagesDialog", EmptyPdfDialog)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(fail_if_called))

    window.show_pdf_to_images_dialog()

    assert captured["kwargs"]["initial_source"] is None
    assert captured["kwargs"]["initial_directory"] == str(window._initial_open_directory())


def test_pdf_to_images_dialog_rotates_selected_page(
    qtbot,  # type: ignore[no-untyped-def]
    sample_pdf: Path,
) -> None:
    dialog = PdfToImagesDialog(
        initial_source=sample_pdf,
    )
    qtbot.addWidget(dialog)

    assert not dialog.page_list.item(0).icon().isNull()
    icon_before = dialog.page_list.item(0).icon().pixmap(72, 52).cacheKey()
    dialog.destination_edit.setText("C:/temp/imagens")
    dialog.page_list.setCurrentRow(0)
    dialog.rotate_selected_right()

    icon_after = dialog.page_list.item(0).icon().pixmap(72, 52).cacheKey()
    assert dialog.ordered_pages == (0, 1, 2)
    assert dialog.rotations == (90, 0, 0)
    assert icon_after != icon_before
    assert dialog.image_format == "png"


def test_pdf_to_images_dialog_keeps_action_buttons_visible_when_compact(
    qtbot,  # type: ignore[no-untyped-def]
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    dialog = PdfToImagesDialog(initial_source=sample_pdf)
    qtbot.addWidget(dialog)
    dialog.destination_edit.setText(str(tmp_path))

    dialog.resize(560, 460)
    dialog.show()
    qtbot.waitExposed(dialog)

    button_bottom = dialog.accept_button.mapTo(
        dialog,
        dialog.accept_button.rect().bottomRight(),
    ).y()
    assert dialog.minimumHeight() <= 460
    assert dialog.scroll_area.isVisible()
    assert dialog.accept_button.isVisible()
    assert button_bottom <= dialog.rect().bottom()


def test_text_watermark_dialog_uses_active_document_text_and_destination(
    qtbot,  # type: ignore[no-untyped-def]
    monkeypatch,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    window.open_pdf(sample_pdf)
    qtbot.waitUntil(lambda: window.session.is_active and not window._opening, timeout=10_000)
    qtbot.waitUntil(lambda: not window._is_busy, timeout=10_000)

    destination = tmp_path / "com_marca.pdf"
    captured: dict[str, object] = {}

    class AcceptedWatermarkDialog:
        def __init__(self, *args, **kwargs) -> None:
            captured["args"] = args
            captured["kwargs"] = kwargs
            self.destination = destination
            self.watermark_text = "CONFIDENCIAL"
            self.remove_requested = False

        def exec(self) -> int:
            return 1

        def get_config(self):  # type: ignore[no-untyped-def]
            from hefe_pdf.models.watermark_config import TextWatermarkConfig

            return TextWatermarkConfig(text=self.watermark_text)

        @property
        def continue_editing(self) -> bool:
            return False

    def capture_begin_text_watermark(
        source: Path,
        target: Path,
        text: str,
        *,
        allow_replace: bool,
        continue_editing: bool,
        save_suggestion: Path,
    ) -> None:
        captured["source"] = source
        captured["destination"] = target
        captured["text"] = text
        captured["allow_replace"] = allow_replace
        captured["continue_editing"] = continue_editing
        captured["save_suggestion"] = save_suggestion

    monkeypatch.setattr(main_window_module, "TextWatermarkDialog", AcceptedWatermarkDialog)
    monkeypatch.setattr(window, "_begin_text_watermark", capture_begin_text_watermark)

    window.show_text_watermark_dialog()

    assert captured["source"] == sample_pdf
    assert captured["destination"] == destination
    assert captured["text"] == "CONFIDENCIAL"
    assert captured["allow_replace"] is False
    assert captured["continue_editing"] is False
    assert captured["save_suggestion"] == sample_pdf.with_name(f"{sample_pdf.stem}_marca_dagua.pdf")
    assert captured["kwargs"]["source_name"] == window.session.display_name


def test_page_numbering_dialog_uses_active_document_options_and_destination(
    qtbot,  # type: ignore[no-untyped-def]
    monkeypatch,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    window.open_pdf(sample_pdf)
    qtbot.waitUntil(lambda: window.session.is_active and not window._opening, timeout=10_000)
    qtbot.waitUntil(lambda: not window._is_busy, timeout=10_000)

    destination = tmp_path / "numerado.pdf"
    captured: dict[str, object] = {}

    class AcceptedNumberingDialog:
        def __init__(self, *args, **kwargs) -> None:
            captured["args"] = args
            captured["kwargs"] = kwargs
            self.destination = destination
            self.start_number = 5
            self.position = "top-right"
            self.number_format = "Pagina {page} de {total}"
            self.page_numbers = (0, 2)
            self.font_size = 18
            self.color = "#CC2233"
            self.opacity = 0.55

        def exec(self) -> int:
            return 1

    def capture_begin_page_numbering(
        source: Path,
        target: Path,
        *,
        start_number: int,
        position: str,
        number_format: str,
        page_numbers: tuple[int, ...],
        font_size: int,
        color: str,
        opacity: float,
        allow_replace: bool,
        continue_editing: bool,
        save_suggestion: Path,
    ) -> None:
        captured["source"] = source
        captured["destination"] = target
        captured["start_number"] = start_number
        captured["position"] = position
        captured["number_format"] = number_format
        captured["page_numbers"] = page_numbers
        captured["font_size"] = font_size
        captured["color"] = color
        captured["opacity"] = opacity
        captured["allow_replace"] = allow_replace
        captured["continue_editing"] = continue_editing
        captured["save_suggestion"] = save_suggestion

    monkeypatch.setattr(main_window_module, "PageNumberingDialog", AcceptedNumberingDialog)
    monkeypatch.setattr(window, "_begin_page_numbering", capture_begin_page_numbering)

    window.show_page_numbering_dialog()

    assert captured["source"] == sample_pdf
    assert captured["destination"] == destination
    assert captured["start_number"] == 5
    assert captured["position"] == "top-right"
    assert captured["number_format"] == "Pagina {page} de {total}"
    assert captured["page_numbers"] == (0, 2)
    assert captured["font_size"] == 18
    assert captured["color"] == "#CC2233"
    assert captured["opacity"] == 0.55
    assert captured["allow_replace"] is False
    assert captured["continue_editing"] is False
    assert captured["save_suggestion"] == sample_pdf.with_name(f"{sample_pdf.stem}_numerado.pdf")
    assert captured["kwargs"]["source_name"] == window.session.display_name
    assert captured["kwargs"]["page_count"] == window.session.page_count


def test_compress_pdf_dialog_uses_active_document_level_and_destination(
    qtbot,  # type: ignore[no-untyped-def]
    monkeypatch,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    window.open_pdf(sample_pdf)
    qtbot.waitUntil(lambda: window.session.is_active and not window._opening, timeout=10_000)
    qtbot.waitUntil(lambda: not window._is_busy, timeout=10_000)

    destination = tmp_path / "compactado.pdf"
    captured: dict[str, object] = {}

    class AcceptedCompressDialog:
        def __init__(self, *args, **kwargs) -> None:
            captured["args"] = args
            captured["kwargs"] = kwargs
            self.destination = destination
            self.compression_level = "strong"

        def exec(self) -> int:
            return 1

    def capture_begin_compress_pdf(
        source: Path,
        target: Path,
        *,
        compression_level: str,
        allow_replace: bool,
        continue_editing: bool,
        save_suggestion: Path,
    ) -> None:
        captured["source"] = source
        captured["destination"] = target
        captured["compression_level"] = compression_level
        captured["allow_replace"] = allow_replace
        captured["continue_editing"] = continue_editing
        captured["save_suggestion"] = save_suggestion

    monkeypatch.setattr(main_window_module, "CompressPdfDialog", AcceptedCompressDialog)
    monkeypatch.setattr(window, "_begin_compress_pdf", capture_begin_compress_pdf)

    window.show_compress_pdf_dialog()

    assert captured["source"] == sample_pdf
    assert captured["destination"] == destination
    assert captured["compression_level"] == "strong"
    assert captured["allow_replace"] is False
    assert captured["continue_editing"] is False
    assert captured["save_suggestion"] == sample_pdf.with_name(f"{sample_pdf.stem}_compactado.pdf")
    assert captured["kwargs"]["source_name"] == window.session.display_name
