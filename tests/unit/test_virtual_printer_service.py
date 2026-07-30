from __future__ import annotations

import json
import os
import secrets
import time
from pathlib import Path

import pytest
from pypdf import PdfWriter

import hefe_pdf.services.virtual_printer_service as printer_service
import hefe_pdf.utils.paths as paths_module
from hefe_pdf.config import (
    VIRTUAL_PRINTER_CONFIG_VERSION,
    VIRTUAL_PRINTER_NAME,
    VIRTUAL_PRINTER_PIPE_NAME,
    VIRTUAL_PRINTER_TRANSPORT,
)
from hefe_pdf.services.virtual_printer_service import (
    VirtualPrinterError,
    VirtualPrinterOutputWatcher,
    VirtualPrinterPipeServer,
    ensure_virtual_printer_receiver_ready,
    is_virtual_printer_configured,
    is_virtual_printer_receiver_ready,
    launch_printed_document,
    virtual_printer_capture_directory,
)
from hefe_pdf.utils.paths import virtual_printer_config_path


def _write_pdf(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    with path.open("wb") as stream:
        writer.write(stream)


def _pdf_bytes(tmp_path: Path) -> bytes:
    path = tmp_path / "source.pdf"
    _write_pdf(path)
    return path.read_bytes()


def _redirect_application_paths(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> tuple[Path, Path]:
    private_directory = tmp_path / "temporarios"
    capture_directory = private_directory / "printer-capture"
    capture_directory.mkdir(parents=True)
    monkeypatch.setattr(paths_module, "private_temp_directory", lambda: private_directory)
    monkeypatch.setattr(
        paths_module,
        "printer_capture_directory",
        lambda: capture_directory,
    )
    monkeypatch.setattr(printer_service, "private_temp_directory", lambda: private_directory)
    monkeypatch.setattr(
        printer_service,
        "printer_capture_directory",
        lambda: capture_directory,
    )
    monkeypatch.setattr(
        paths_module,
        "app_data_directory",
        lambda: tmp_path / "dados",
    )
    return capture_directory, private_directory


def _write_configuration(capture_directory: Path) -> None:
    path = virtual_printer_config_path()
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "version": VIRTUAL_PRINTER_CONFIG_VERSION,
                "printer_name": VIRTUAL_PRINTER_NAME,
                "transport": VIRTUAL_PRINTER_TRANSPORT,
                "pipe_name": VIRTUAL_PRINTER_PIPE_NAME,
                "capture_directory": str(capture_directory),
            }
        ),
        encoding="utf-8",
    )


@pytest.mark.skipif(os.name != "nt", reason="Named pipes Win32 exigem Windows.")
def test_pipe_server_captures_one_pdf_job(tmp_path: Path) -> None:
    capture_directory = tmp_path / "capture"
    pipe_name = rf"\\.\pipe\HefePdfTest-{secrets.token_hex(8)}"
    server = VirtualPrinterPipeServer(
        pipe_name=pipe_name,
        capture_directory=capture_directory,
    )
    server.start()
    try:
        with Path(pipe_name).open("wb", buffering=0) as connection:
            connection.write(_pdf_bytes(tmp_path))
        candidates: list[Path] = []
        for _attempt in range(100):
            candidates = list(capture_directory.glob("hefe-print-*.pdf"))
            if candidates:
                break
            time.sleep(0.01)
        assert len(candidates) == 1
        assert candidates[0].read_bytes().startswith(b"%PDF-")
        assert server.pop_error() is None
    finally:
        server.stop()


def test_output_watcher_moves_completed_pdf_to_private_directory(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    capture_directory, _private_directory = _redirect_application_paths(
        monkeypatch,
        tmp_path,
    )
    source = capture_directory / "hefe-print-source.pdf"
    destination = paths_module.new_print_job_path()
    _write_pdf(source)
    watcher = VirtualPrinterOutputWatcher(
        capture_directory=capture_directory,
        stability_polls=1,
        path_factory=lambda: destination,
    )

    assert watcher.poll() is None
    assert watcher.poll() == destination
    assert destination.is_file()
    assert not source.exists()


def test_output_watcher_ignores_partial_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    capture_directory, _private_directory = _redirect_application_paths(
        monkeypatch,
        tmp_path,
    )
    (capture_directory / "hefe-print-incomplete.partial").write_bytes(b"%PDF-")
    watcher = VirtualPrinterOutputWatcher(capture_directory=capture_directory)

    assert watcher.poll() is None


def test_output_watcher_rejects_and_removes_invalid_pdf(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    capture_directory, _private_directory = _redirect_application_paths(
        monkeypatch,
        tmp_path,
    )
    source = capture_directory / "hefe-print-invalid.pdf"
    source.write_bytes(b"conteudo que nao e PDF")
    watcher = VirtualPrinterOutputWatcher(
        capture_directory=capture_directory,
        stability_polls=1,
    )

    assert watcher.poll() is None
    with pytest.raises(VirtualPrinterError, match="invalid_print_job"):
        watcher.poll()
    assert not source.exists()


def test_configuration_requires_expected_pipe_and_capture_directory(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    capture_directory, _private_directory = _redirect_application_paths(
        monkeypatch,
        tmp_path,
    )
    _write_configuration(capture_directory)

    assert is_virtual_printer_configured()
    assert virtual_printer_capture_directory() == capture_directory

    configuration = json.loads(virtual_printer_config_path().read_text(encoding="utf-8"))
    configuration["pipe_name"] = r"\\.\pipe\OutroProduto"
    virtual_printer_config_path().write_text(
        json.dumps(configuration),
        encoding="utf-8",
    )
    assert not is_virtual_printer_configured()


@pytest.mark.skipif(os.name != "nt", reason="Named pipes Win32 exigem Windows.")
def test_receiver_readiness_detects_listening_named_pipe(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    pipe_name = rf"\\.\pipe\HefePdfReady-{secrets.token_hex(8)}"
    server = VirtualPrinterPipeServer(
        pipe_name=pipe_name,
        capture_directory=tmp_path / "capture",
    )
    monkeypatch.setattr(printer_service, "is_virtual_printer_configured", lambda: True)
    monkeypatch.setattr(
        printer_service,
        "virtual_printer_configuration",
        lambda: {"pipe_name": pipe_name},
    )
    server.start()
    try:
        assert is_virtual_printer_receiver_ready(wait_timeout_ms=100)
    finally:
        server.stop()


def test_ensure_receiver_launches_and_waits_until_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [0.0]
    launches: list[tuple[str, ...]] = []
    monkeypatch.setattr(printer_service, "is_virtual_printer_configured", lambda: True)

    ensure_virtual_printer_receiver_ready(
        timeout_seconds=1.0,
        readiness_check=lambda: clock[0] >= 0.3,
        launcher=lambda arguments: launches.append(tuple(arguments)),
        monotonic=lambda: clock[0],
        sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds),
    )

    assert launches == [("--print-receiver", "--wait-for-receiver-lock")]


def test_ensure_receiver_fails_when_pipe_never_becomes_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [0.0]
    monkeypatch.setattr(printer_service, "is_virtual_printer_configured", lambda: True)

    with pytest.raises(VirtualPrinterError, match="print_receiver_unavailable"):
        ensure_virtual_printer_receiver_ready(
            timeout_seconds=0.25,
            readiness_check=lambda: False,
            launcher=lambda _arguments: object(),
            monotonic=lambda: clock[0],
            sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds),
        )


def test_printed_document_launcher_uses_internal_flag(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _capture_directory, _private_directory = _redirect_application_paths(
        monkeypatch,
        tmp_path,
    )
    print_job = paths_module.new_print_job_path()
    _write_pdf(print_job)
    launched: list[list[str]] = []

    def fake_popen(command, **_options):  # type: ignore[no-untyped-def]
        launched.append(list(command))
        return object()

    monkeypatch.setattr(printer_service.subprocess, "Popen", fake_popen)

    launch_printed_document(print_job)

    assert launched
    assert launched[0][-2:] == ["--printed-document", str(print_job)]


def test_printed_document_launcher_refuses_unmanaged_file(
    tmp_path: Path,
) -> None:
    with pytest.raises(VirtualPrinterError, match="unmanaged_print_job"):
        launch_printed_document(tmp_path / "documento.pdf")
