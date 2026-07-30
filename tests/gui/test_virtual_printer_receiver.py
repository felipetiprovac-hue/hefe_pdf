from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication

import hefe_pdf.ui.virtual_printer_controller as controller_module
from hefe_pdf.ui.virtual_printer_controller import VirtualPrinterReceiverController


class _OneJobWatcher:
    def __init__(self, job: Path) -> None:
        self._job = job

    def poll(self) -> Path | None:
        job = self._job
        self._job = None
        return job


class _FakeServer:
    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def pop_error(self) -> str | None:
        return None


class _FakeApplication:
    def __init__(self) -> None:
        self.quit_called = False

    def quit(self) -> None:
        self.quit_called = True


def test_receiver_launches_hefe_pdf_when_print_job_arrives(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    application = QApplication.instance()
    assert isinstance(application, QApplication)
    job = tmp_path / "hefe-print-test.pdf"
    launched: list[Path] = []
    monkeypatch.setattr(controller_module, "is_virtual_printer_configured", lambda: True)
    controller = VirtualPrinterReceiverController(
        application,
        watcher=_OneJobWatcher(job),  # type: ignore[arg-type]
        server=_FakeServer(),  # type: ignore[arg-type]
        printed_document_launcher=lambda path: launched.append(path),
        poll_interval_ms=10,
        show_tray_icon=False,
    )

    assert controller.start()
    qtbot.waitUntil(lambda: launched == [job], timeout=1_000)
    controller.stop()


def test_receiver_does_not_start_without_installed_configuration(
    monkeypatch,
) -> None:  # type: ignore[no-untyped-def]
    application = QApplication.instance()
    assert isinstance(application, QApplication)
    monkeypatch.setattr(controller_module, "is_virtual_printer_configured", lambda: False)
    controller = VirtualPrinterReceiverController(
        application,
        show_tray_icon=False,
    )

    assert not controller.start()


def test_restart_action_launches_replacement_waiting_for_lock() -> None:
    application = QApplication.instance()
    assert isinstance(application, QApplication)
    launches: list[tuple[str, ...]] = []
    fake_application = _FakeApplication()
    controller = VirtualPrinterReceiverController(
        application,
        application_launcher=lambda arguments: launches.append(arguments),
        show_tray_icon=False,
    )
    controller._application = fake_application  # type: ignore[assignment]

    controller._restart_receiver()

    assert launches == [("--print-receiver", "--wait-for-receiver-lock")]
    assert fake_application.quit_called
