from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Slot
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from hefe_pdf.config import VIRTUAL_PRINTER_POLL_INTERVAL_MS
from hefe_pdf.resources.icons import application_icon
from hefe_pdf.services.virtual_printer_service import (
    VirtualPrinterError,
    VirtualPrinterOutputWatcher,
    VirtualPrinterPipeServer,
    is_virtual_printer_configured,
    launch_hefe_pdf,
    launch_printed_document,
)
from hefe_pdf.utils.logging_setup import LOGGER_NAME
from hefe_pdf.utils.paths import remove_print_job_file


class VirtualPrinterReceiverController(QObject):
    """Mantém o receptor em segundo plano e encaminha trabalhos para a interface."""

    def __init__(
        self,
        application: QApplication,
        *,
        watcher: VirtualPrinterOutputWatcher | None = None,
        server: VirtualPrinterPipeServer | None = None,
        printed_document_launcher: Callable[[Path], object] = launch_printed_document,
        application_launcher: Callable[[tuple[str, ...]], object] = launch_hefe_pdf,
        poll_interval_ms: int = VIRTUAL_PRINTER_POLL_INTERVAL_MS,
        show_tray_icon: bool = True,
    ) -> None:
        super().__init__(application)
        self._application = application
        self._watcher = watcher
        self._server = server
        self._printed_document_launcher = printed_document_launcher
        self._application_launcher = application_launcher
        self._logger = logging.getLogger(LOGGER_NAME)
        self._previous_quit_on_last_window_closed = application.quitOnLastWindowClosed()
        self._timer = QTimer(self)
        self._timer.setInterval(max(10, poll_interval_ms))
        self._timer.timeout.connect(self._poll)
        self._tray_icon: QSystemTrayIcon | None = None
        self._tray_menu: QMenu | None = None
        if show_tray_icon and QSystemTrayIcon.isSystemTrayAvailable():
            self._create_tray_icon()

    def start(self) -> bool:
        if not is_virtual_printer_configured():
            return False
        if self._watcher is None:
            try:
                self._watcher = VirtualPrinterOutputWatcher()
            except VirtualPrinterError:
                return False
        if self._server is None:
            try:
                self._server = VirtualPrinterPipeServer()
            except VirtualPrinterError:
                return False
        try:
            self._server.start()
        except VirtualPrinterError:
            return False
        self._application.setQuitOnLastWindowClosed(False)
        if self._tray_icon is not None:
            self._tray_icon.show()
        self._timer.start()
        QTimer.singleShot(0, self._poll)
        return True

    def stop(self) -> None:
        self._timer.stop()
        if self._server is not None:
            self._server.stop()
        self._application.setQuitOnLastWindowClosed(self._previous_quit_on_last_window_closed)
        if self._tray_icon is not None:
            self._tray_icon.hide()

    @Slot()
    def _poll(self) -> None:
        if not is_virtual_printer_configured():
            self.stop()
            self._application.quit()
            return
        if self._watcher is None:
            self.stop()
            self._application.quit()
            return
        if self._server is not None and self._server.pop_error() is not None:
            self._logger.warning("virtual_printer_receive_failed category=named_pipe_capture")
            self._notify("Nao foi possivel receber a impressao.")
            self.stop()
            self._application.quit()
            return
        try:
            print_job = self._watcher.poll()
        except VirtualPrinterError as error:
            self._logger.warning(
                "virtual_printer_receive_failed category=%s",
                str(error),
            )
            self._notify("Não foi possível receber a impressão.")
            return
        if print_job is None:
            return
        try:
            self._printed_document_launcher(print_job)
        except VirtualPrinterError as error:
            remove_print_job_file(print_job)
            self._logger.warning(
                "virtual_printer_open_failed category=%s",
                str(error),
            )
            self._notify("A impressão foi recebida, mas o HEFE PDF não pôde ser aberto.")

    @Slot()
    def _open_application(self) -> None:
        try:
            self._application_launcher(())
        except VirtualPrinterError as error:
            self._logger.warning(
                "virtual_printer_application_failed category=%s",
                str(error),
            )
            self._notify("Não foi possível abrir o HEFE PDF.")

    @Slot()
    def _restart_receiver(self) -> None:
        try:
            self._application_launcher(("--print-receiver", "--wait-for-receiver-lock"))
        except VirtualPrinterError as error:
            self._logger.warning(
                "virtual_printer_restart_failed category=%s",
                str(error),
            )
            self._notify("Não foi possível reiniciar o receptor.")
            return
        self._application.quit()

    def _create_tray_icon(self) -> None:
        tray_icon = QSystemTrayIcon(application_icon(), self)
        tray_icon.setToolTip("Receptor da impressora HEFE PDF")
        menu = QMenu()
        open_action = menu.addAction("Abrir HEFE PDF")
        open_action.triggered.connect(self._open_application)
        menu.addSeparator()
        restart_action = menu.addAction("Reiniciar receptor")
        restart_action.triggered.connect(self._restart_receiver)
        tray_icon.setContextMenu(menu)
        tray_icon.activated.connect(
            lambda reason: (
                self._open_application()
                if reason == QSystemTrayIcon.ActivationReason.DoubleClick
                else None
            )
        )
        self._tray_icon = tray_icon
        self._tray_menu = menu

    def _notify(self, message: str) -> None:
        if self._tray_icon is not None:
            self._tray_icon.showMessage("HEFE PDF", message)
