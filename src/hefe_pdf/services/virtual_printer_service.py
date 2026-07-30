from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hefe_pdf.config import (
    PRINT_JOB_FILE_PREFIX,
    VIRTUAL_PRINTER_CONFIG_VERSION,
    VIRTUAL_PRINTER_NAME,
    VIRTUAL_PRINTER_PIPE_NAME,
    VIRTUAL_PRINTER_TRANSPORT,
)
from hefe_pdf.utils.paths import (
    new_print_job_path,
    printer_capture_directory,
    private_temp_directory,
    virtual_printer_config_path,
)


class VirtualPrinterError(Exception):
    """Falha sanitizada ao receber ou encaminhar uma impressao."""


@dataclass(frozen=True, slots=True)
class _FileSignature:
    size: int
    modified_ns: int


@dataclass(slots=True)
class _ObservedOutput:
    signature: _FileSignature
    stable_count: int = 0


class VirtualPrinterPipeServer:
    """Recebe um PDF por trabalho usando um named pipe local do Windows."""

    def __init__(
        self,
        *,
        pipe_name: str | None = None,
        capture_directory: Path | None = None,
    ) -> None:
        configuration = None
        if pipe_name is None or capture_directory is None:
            configuration = virtual_printer_configuration()
        self.pipe_name = pipe_name if pipe_name is not None else str(configuration["pipe_name"])
        self.capture_directory = (
            Path(capture_directory)
            if capture_directory is not None
            else Path(configuration["capture_directory"])
        )
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._ready_event = threading.Event()
        self._handle_lock = threading.Lock()
        self._current_handle: int | None = None
        self._error_lock = threading.Lock()
        self._pending_error: str | None = None
        self._startup_error: str | None = None

    def start(self) -> None:
        if os.name != "nt":
            raise VirtualPrinterError("print_receiver_unsupported")
        if self._thread is not None and self._thread.is_alive():
            return
        try:
            self.capture_directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        except OSError as error:
            raise VirtualPrinterError("print_capture_unavailable") from error

        self._stop_event.clear()
        self._ready_event.clear()
        self._startup_error = None
        self._thread = threading.Thread(
            target=self._run,
            name="hefe-pdf-print-receiver",
            daemon=True,
        )
        self._thread.start()
        if not self._ready_event.wait(timeout=2.0) or self._startup_error is not None:
            self.stop()
            raise VirtualPrinterError(self._startup_error or "print_receiver_unavailable")

    def stop(self) -> None:
        self._stop_event.set()
        with self._handle_lock:
            handle = self._current_handle
        if handle is not None and os.name == "nt":
            import ctypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CancelIoEx(ctypes.c_void_p(handle), None)
            kernel32.DisconnectNamedPipe(ctypes.c_void_p(handle))
        thread = self._thread
        self._thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)

    def pop_error(self) -> str | None:
        with self._error_lock:
            error = self._pending_error
            self._pending_error = None
        return error

    def _run(self) -> None:
        first_attempt = True
        while not self._stop_event.is_set():
            try:
                handle = _create_named_pipe(self.pipe_name)
            except OSError:
                if first_attempt:
                    self._startup_error = "print_receiver_unavailable"
                    self._ready_event.set()
                else:
                    self._record_error("print_receiver_failed")
                return
            first_attempt = False
            with self._handle_lock:
                self._current_handle = handle
            self._ready_event.set()
            try:
                if not _connect_named_pipe(handle):
                    if not self._stop_event.is_set():
                        self._record_error("print_receiver_failed")
                    continue
                if not self._stop_event.is_set():
                    self._receive_job(handle)
            finally:
                _close_named_pipe(handle)
                with self._handle_lock:
                    if self._current_handle == handle:
                        self._current_handle = None

    def _receive_job(self, handle: int) -> None:
        token = secrets.token_hex(16)
        partial = self.capture_directory / f"{PRINT_JOB_FILE_PREFIX}{token}.partial"
        completed = partial.with_suffix(".pdf")
        try:
            with partial.open("xb") as stream:
                for chunk in _read_named_pipe(handle, self._stop_event):
                    stream.write(chunk)
                stream.flush()
                os.fsync(stream.fileno())
            if self._stop_event.is_set():
                partial.unlink(missing_ok=True)
                return
            if not _looks_like_complete_pdf(partial):
                partial.unlink(missing_ok=True)
                self._record_error("invalid_print_job")
                return
            partial.replace(completed)
        except OSError:
            with suppress(OSError):
                partial.unlink(missing_ok=True)
            if not self._stop_event.is_set():
                self._record_error("print_capture_failed")

    def _record_error(self, category: str) -> None:
        with self._error_lock:
            self._pending_error = category


class VirtualPrinterOutputWatcher:
    """Move PDFs recebidos da porta local para a area privada do HEFE PDF."""

    def __init__(
        self,
        *,
        capture_directory: Path | None = None,
        stability_polls: int = 1,
        path_factory: Callable[[], Path] | None = None,
    ) -> None:
        self.capture_directory = (
            Path(capture_directory)
            if capture_directory is not None
            else virtual_printer_capture_directory()
        )
        self.stability_polls = max(1, stability_polls)
        self._path_factory = path_factory or new_print_job_path
        self._observed: dict[Path, _ObservedOutput] = {}

    def poll(self) -> Path | None:
        try:
            candidates = self._capture_candidates()
        except OSError as error:
            raise VirtualPrinterError("print_capture_unavailable") from error

        current = set(candidates)
        self._observed = {
            path: observed for path, observed in self._observed.items() if path in current
        }

        for candidate in candidates:
            try:
                stat = candidate.stat()
            except FileNotFoundError:
                self._observed.pop(candidate, None)
                continue
            except OSError as error:
                raise VirtualPrinterError("print_output_unavailable") from error

            signature = _FileSignature(
                size=stat.st_size,
                modified_ns=stat.st_mtime_ns,
            )
            observed = self._observed.get(candidate)
            if observed is None or observed.signature != signature:
                self._observed[candidate] = _ObservedOutput(signature=signature)
                continue

            observed.stable_count += 1
            if observed.stable_count < self.stability_polls:
                continue
            if not _can_open_exclusively(candidate):
                continue
            if not _looks_like_complete_pdf(candidate):
                _remove_capture_file(candidate, self.capture_directory)
                self._observed.pop(candidate, None)
                raise VirtualPrinterError("invalid_print_job")

            destination = self._path_factory()
            if not _is_managed_print_job(destination) or destination.exists():
                raise VirtualPrinterError("invalid_print_destination")
            try:
                candidate.replace(destination)
            except OSError as error:
                raise VirtualPrinterError("print_output_move_failed") from error
            self._observed.pop(candidate, None)
            return destination
        return None

    def _capture_candidates(self) -> list[Path]:
        directory = self.capture_directory
        candidates: list[tuple[int, str, Path]] = []
        for path in directory.glob(f"{PRINT_JOB_FILE_PREFIX}*.pdf"):
            if path.is_symlink() or not path.is_file():
                continue
            stat = path.stat()
            candidates.append((stat.st_mtime_ns, path.name, path))
        return [item[2] for item in sorted(candidates)]


def virtual_printer_configuration() -> dict[str, Any]:
    configuration = _read_virtual_printer_configuration()
    if not _configuration_is_valid(configuration):
        raise VirtualPrinterError("virtual_printer_not_configured")
    return configuration


def virtual_printer_capture_directory() -> Path:
    return Path(virtual_printer_configuration()["capture_directory"])


def is_virtual_printer_configured() -> bool:
    try:
        configuration = _read_virtual_printer_configuration()
    except VirtualPrinterError:
        return False
    return _configuration_is_valid(configuration)


def is_virtual_printer_receiver_ready(*, wait_timeout_ms: int = 0) -> bool:
    if os.name != "nt" or not is_virtual_printer_configured():
        return False
    try:
        pipe_name = str(virtual_printer_configuration()["pipe_name"])
        return _wait_named_pipe(pipe_name, max(0, int(wait_timeout_ms)))
    except (OSError, VirtualPrinterError):
        return False


def ensure_virtual_printer_receiver_ready(
    *,
    timeout_seconds: float = 5.0,
    readiness_check: Callable[[], bool] | None = None,
    launcher: Callable[[Sequence[str]], object] | None = None,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    if not is_virtual_printer_configured():
        raise VirtualPrinterError("virtual_printer_not_configured")

    check = readiness_check or is_virtual_printer_receiver_ready
    start_receiver = launcher or launch_hefe_pdf
    if check():
        return

    deadline = monotonic() + max(0.1, float(timeout_seconds))
    next_launch = 0.0
    while monotonic() < deadline:
        now = monotonic()
        if now >= next_launch:
            with suppress(VirtualPrinterError):
                start_receiver(("--print-receiver", "--wait-for-receiver-lock"))
            next_launch = now + 0.5
        sleep(0.1)
        if check():
            return
    raise VirtualPrinterError("print_receiver_unavailable")


def launch_hefe_pdf(arguments: Sequence[str]) -> subprocess.Popen[bytes]:
    command = _application_command(arguments)
    options: dict[str, Any] = {
        "close_fds": True,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        options["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        return subprocess.Popen(command, **options)
    except OSError as error:
        raise VirtualPrinterError("application_launch_failed") from error


def launch_printed_document(path: Path) -> subprocess.Popen[bytes]:
    candidate = Path(path)
    if not _is_managed_print_job(candidate):
        raise VirtualPrinterError("unmanaged_print_job")
    return launch_hefe_pdf(("--printed-document", str(candidate)))


def _read_virtual_printer_configuration() -> dict[str, Any]:
    path = virtual_printer_config_path()
    try:
        configuration: Any = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise VirtualPrinterError("virtual_printer_not_configured") from error
    if not isinstance(configuration, dict):
        raise VirtualPrinterError("virtual_printer_not_configured")
    return configuration


def _configuration_is_valid(configuration: dict[str, Any]) -> bool:
    capture_value = configuration.get("capture_directory")
    if not isinstance(capture_value, str) or not capture_value:
        return False
    capture_directory = Path(capture_value)
    expected_directory = printer_capture_directory()
    try:
        capture_matches = (
            capture_directory.is_absolute()
            and capture_directory.resolve() == expected_directory.resolve()
        )
    except OSError:
        return False
    return (
        configuration.get("version") == VIRTUAL_PRINTER_CONFIG_VERSION
        and configuration.get("printer_name") == VIRTUAL_PRINTER_NAME
        and configuration.get("transport") == VIRTUAL_PRINTER_TRANSPORT
        and configuration.get("pipe_name") == VIRTUAL_PRINTER_PIPE_NAME
        and capture_matches
        and capture_directory.is_dir()
    )


def _create_named_pipe(pipe_name: str) -> int:
    import ctypes
    from ctypes import wintypes

    pipe_access_inbound = 0x00000001
    pipe_type_byte = 0x00000000
    pipe_readmode_byte = 0x00000000
    pipe_wait = 0x00000000
    pipe_reject_remote_clients = 0x00000008
    invalid_handle = ctypes.c_void_p(-1).value

    class SecurityAttributes(ctypes.Structure):
        _fields_ = (
            ("nLength", wintypes.DWORD),
            ("lpSecurityDescriptor", wintypes.LPVOID),
            ("bInheritHandle", wintypes.BOOL),
        )

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    descriptor = wintypes.LPVOID()
    convert = advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW
    convert.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.LPVOID),
        ctypes.POINTER(wintypes.DWORD),
    )
    convert.restype = wintypes.BOOL
    sddl_revision_1 = 1
    sddl = "D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GA;;;AU)"
    if not convert(sddl, sddl_revision_1, ctypes.byref(descriptor), None):
        raise ctypes.WinError(ctypes.get_last_error())

    attributes = SecurityAttributes(
        ctypes.sizeof(SecurityAttributes),
        descriptor,
        False,
    )
    create_pipe = kernel32.CreateNamedPipeW
    create_pipe.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.POINTER(SecurityAttributes),
    )
    create_pipe.restype = wintypes.HANDLE
    try:
        handle = create_pipe(
            pipe_name,
            pipe_access_inbound,
            pipe_type_byte | pipe_readmode_byte | pipe_wait | pipe_reject_remote_clients,
            1,
            1024 * 1024,
            1024 * 1024,
            0,
            ctypes.byref(attributes),
        )
        if handle in (None, invalid_handle):
            raise ctypes.WinError(ctypes.get_last_error())
        return int(handle)
    finally:
        kernel32.LocalFree(descriptor)


def _wait_named_pipe(pipe_name: str, timeout_ms: int) -> bool:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    wait_named_pipe = kernel32.WaitNamedPipeW
    wait_named_pipe.argtypes = (wintypes.LPCWSTR, wintypes.DWORD)
    wait_named_pipe.restype = wintypes.BOOL
    return bool(wait_named_pipe(pipe_name, timeout_ms))


def _connect_named_pipe(handle: int) -> bool:
    import ctypes
    from ctypes import wintypes

    error_pipe_connected = 535
    error_operation_aborted = 995
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    connect = kernel32.ConnectNamedPipe
    connect.argtypes = (wintypes.HANDLE, wintypes.LPVOID)
    connect.restype = wintypes.BOOL
    if connect(wintypes.HANDLE(handle), None):
        return True
    error = ctypes.get_last_error()
    if error == error_pipe_connected:
        return True
    if error == error_operation_aborted:
        return False
    raise ctypes.WinError(error)


def _read_named_pipe(
    handle: int,
    stop_event: threading.Event,
):
    import ctypes
    from ctypes import wintypes

    error_broken_pipe = 109
    error_no_data = 232
    error_operation_aborted = 995
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    read_file = kernel32.ReadFile
    read_file.argtypes = (
        wintypes.HANDLE,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        wintypes.LPVOID,
    )
    read_file.restype = wintypes.BOOL
    buffer = ctypes.create_string_buffer(1024 * 1024)
    read_count = wintypes.DWORD()
    while not stop_event.is_set():
        if read_file(
            wintypes.HANDLE(handle),
            buffer,
            len(buffer),
            ctypes.byref(read_count),
            None,
        ):
            if read_count.value:
                yield buffer.raw[: read_count.value]
            continue
        error = ctypes.get_last_error()
        if error in (error_broken_pipe, error_no_data, error_operation_aborted):
            return
        raise ctypes.WinError(error)


def _close_named_pipe(handle: int) -> None:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.DisconnectNamedPipe(wintypes.HANDLE(handle))
    kernel32.CloseHandle(wintypes.HANDLE(handle))


def _application_command(arguments: Sequence[str]) -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, *arguments]
    return [sys.executable, "-m", "hefe_pdf", *arguments]


def _is_managed_print_job(path: Path) -> bool:
    directory = private_temp_directory()
    try:
        return (
            path.parent.resolve() == directory.resolve()
            and path.name.startswith(PRINT_JOB_FILE_PREFIX)
            and path.suffix.casefold() == ".pdf"
        )
    except OSError:
        return False


def _is_capture_job(path: Path, capture_directory: Path) -> bool:
    try:
        return (
            path.parent.resolve() == capture_directory.resolve()
            and path.name.startswith(PRINT_JOB_FILE_PREFIX)
            and path.suffix.casefold() == ".pdf"
            and not path.is_symlink()
        )
    except OSError:
        return False


def _remove_capture_file(path: Path, capture_directory: Path) -> bool:
    if not _is_capture_job(path, capture_directory):
        return False
    try:
        path.unlink(missing_ok=True)
    except OSError:
        return False
    return True


def _looks_like_complete_pdf(path: Path) -> bool:
    try:
        size = path.stat().st_size
        if size < 12:
            return False
        with path.open("rb") as stream:
            header = stream.read(min(1024, size))
            stream.seek(max(0, size - 4096))
            trailer = stream.read()
    except OSError:
        return False
    return b"%PDF-" in header and b"%%EOF" in trailer


def _can_open_exclusively(path: Path) -> bool:
    if os.name != "nt":
        return True

    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel32.CreateFileW
    create_file.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    )
    create_file.restype = wintypes.HANDLE
    close_handle = kernel32.CloseHandle
    close_handle.argtypes = (wintypes.HANDLE,)
    close_handle.restype = wintypes.BOOL
    handle = create_file(
        str(path),
        0x80000000,
        0,
        None,
        3,
        0x80,
        None,
    )
    invalid_handle = ctypes.c_void_p(-1).value
    if handle in (None, invalid_handle):
        return False
    close_handle(handle)
    return True
