from __future__ import annotations

import argparse
import ctypes
import sys
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLockFile, QTimer
from PySide6.QtWidgets import QApplication

from hefe_pdf.config import APP_EXECUTABLE_NAME, APP_NAME, APP_ORGANIZATION, APP_VERSION
from hefe_pdf.resources.icons import application_icon
from hefe_pdf.resources.styles.theme import light_stylesheet
from hefe_pdf.ui.main_window import MainWindow
from hefe_pdf.ui.virtual_printer_controller import VirtualPrinterReceiverController
from hefe_pdf.utils.logging_setup import configure_logging
from hefe_pdf.utils.paths import (
    cleanup_stale_private_temp_files,
    prepare_private_temp_directory,
    remove_print_job_file,
    virtual_printer_receiver_lock_path,
)


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Visualizador e organizador local HEFE PDF")
    parser.add_argument("pdf", nargs="?", help="PDF local para abrir ao iniciar")
    parser.add_argument(
        "--print-receiver",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--printed-document",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--wait-for-receiver-lock",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Inicializa os componentes e encerra automaticamente",
    )
    return parser


def create_application(arguments: Sequence[str] | None = None) -> QApplication:
    existing = QApplication.instance()
    if isinstance(existing, QApplication):
        return existing

    _apply_windows_app_user_model_id()
    qt_arguments = [APP_NAME, *(arguments or [])]
    app = QApplication(qt_arguments)
    QCoreApplication.setApplicationName(APP_NAME)
    QCoreApplication.setApplicationVersion(APP_VERSION)
    QCoreApplication.setOrganizationName(APP_ORGANIZATION)
    app.setWindowIcon(application_icon())
    app.setStyle("Fusion")
    app.setStyleSheet(light_stylesheet())
    return app


def _apply_windows_app_user_model_id() -> None:
    if sys.platform != "win32":
        return
    app_user_model_id = f"{APP_ORGANIZATION}.{APP_EXECUTABLE_NAME}"
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_user_model_id)  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        return


def main(arguments: Sequence[str] | None = None) -> int:
    raw_arguments = list(sys.argv[1:] if arguments is None else arguments)
    parser = build_argument_parser()
    options = parser.parse_args(raw_arguments)
    if options.pdf and options.printed_document:
        parser.error("informe apenas um documento para abrir")
    if options.print_receiver and (options.pdf or options.printed_document):
        parser.error("o receptor de impressão não abre documentos diretamente")
    if options.wait_for_receiver_lock and not options.print_receiver:
        parser.error("--wait-for-receiver-lock exige --print-receiver")

    app = create_application(raw_arguments)
    configure_logging()
    cleanup_stale_private_temp_files()

    if options.print_receiver:
        return _run_virtual_printer_receiver(
            app,
            smoke_test=options.smoke_test,
            wait_for_lock=options.wait_for_receiver_lock,
        )

    window = MainWindow()
    window.show()

    document_to_open = options.printed_document or options.pdf
    if document_to_open:
        QTimer.singleShot(0, lambda: window.open_pdf(document_to_open))
    if options.smoke_test:
        QTimer.singleShot(100, app.quit)

    try:
        return app.exec()
    finally:
        if options.printed_document:
            remove_print_job_file(Path(options.printed_document))


def _run_virtual_printer_receiver(
    app: QApplication,
    *,
    smoke_test: bool,
    wait_for_lock: bool = False,
) -> int:
    prepare_private_temp_directory()
    receiver_lock = QLockFile(str(virtual_printer_receiver_lock_path()))
    receiver_lock.setStaleLockTime(30_000)
    if not receiver_lock.tryLock(5_000 if wait_for_lock else 0):
        return 0

    controller = VirtualPrinterReceiverController(app)
    if not controller.start():
        receiver_lock.unlock()
        return 0
    if smoke_test:
        QTimer.singleShot(100, app.quit)
    try:
        return app.exec()
    finally:
        controller.stop()
        receiver_lock.unlock()
