from pathlib import Path

from PySide6.QtCore import QUrl

from hefe_pdf.ui import main_window as main_window_module
from hefe_pdf.ui.main_window import MainWindow


def test_result_actions_open_file_and_parent_folder(
    qtbot,
    monkeypatch,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    opened: list[QUrl] = []

    class DesktopServices:
        @staticmethod
        def openUrl(url: QUrl) -> bool:  # noqa: N802 - Qt API compatibility
            opened.append(url)
            return True

    monkeypatch.setattr(main_window_module, "QDesktopServices", DesktopServices)
    assert not window.open_result_action.isEnabled()
    assert not window.open_result_folder_action.isEnabled()

    window._remember_result(sample_pdf)

    assert window.open_result_action.isEnabled()
    assert window.open_result_folder_action.isEnabled()

    window.open_last_result()
    window.open_last_result_folder()

    assert [Path(url.toLocalFile()) for url in opened] == [
        sample_pdf,
        sample_pdf.parent,
    ]


def test_open_result_handles_removed_file_and_missing_association(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    result = tmp_path / "resultado.pdf"
    result.write_bytes(b"resultado sintetico")
    window._remember_result(result)

    result.unlink()
    window.open_last_result()

    assert "não está mais disponível" in window.status_message.text()
    assert not window.open_result_action.isEnabled()
    assert window.open_result_folder_action.isEnabled()

    result.write_bytes(b"resultado sintetico")
    window._remember_result(result)

    class DesktopServices:
        @staticmethod
        def openUrl(_url: QUrl) -> bool:  # noqa: N802 - Qt API compatibility
            return False

    monkeypatch.setattr(main_window_module, "QDesktopServices", DesktopServices)
    window.open_last_result()

    assert "aplicativo associado" in window.status_message.text()
