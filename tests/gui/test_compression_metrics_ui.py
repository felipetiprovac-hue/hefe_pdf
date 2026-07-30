from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QMessageBox

from hefe_pdf.services.pdf_export_service import CompressionResult
from hefe_pdf.ui.main_window import MainWindow


def test_compression_success_reports_sizes_and_remembers_result(qtbot, tmp_path: Path) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    destination = tmp_path / "compactado.pdf"
    result = CompressionResult(
        destination=destination,
        source_size=20_480,
        candidate_size=10_240,
        published=True,
    )
    window._compressing_pdf = True

    window._on_compress_pdf_succeeded(result)

    assert window._last_result_path == destination
    assert window.status_message.text() == "PDF compactado: 20,0 KB → 10,0 KB (50,0% menor)."


def test_compression_without_reduction_shows_message_and_does_not_remember_result(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    messages: list[tuple[str, str]] = []
    monkeypatch.setattr(
        QMessageBox,
        "information",
        staticmethod(lambda _parent, title, message: messages.append((str(title), str(message)))),
    )
    result = CompressionResult(
        destination=tmp_path / "nao criado.pdf",
        source_size=10_240,
        candidate_size=12_288,
        published=False,
    )
    window._compressing_pdf = True

    window._on_compress_pdf_succeeded(result)

    assert window._last_result_path is None
    assert window.status_message.text() == (
        "Sem redução: original 10,0 KB, resultado estimado 12,0 KB."
    )
    assert messages == [
        (
            "Arquivo já otimizado",
            "A compactação não reduziria o tamanho do documento. Nenhum arquivo novo foi criado.",
        )
    ]
