"""Build the Windows 11 HEFE PDF virtual-printer MSIX without an SDK install."""

from __future__ import annotations

import ctypes
import os
import shutil
import struct
import subprocess
import sys
import uuid
import zlib
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "print_support"
BUILD_DIR = ROOT / "build"
PACKAGE_DIR = BUILD_DIR / "print-support-package"
DOTNET_BUILD_DIR = BUILD_DIR / "print-support-dotnet"
OUTPUT_PACKAGE = BUILD_DIR / "HefePdf.PrintSupport.msix"

HRESULT = ctypes.c_long
CLSCTX_INPROC_SERVER = 1
STGM_READ_SHARE_DENY_WRITE = 0x20
STGM_WRITE_CREATE_SHARE_EXCLUSIVE = 0x1011
APPX_COMPRESSION_OPTION_NORMAL = 1


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_string(cls, value: str) -> GUID:
        return cls.from_buffer_copy(uuid.UUID(value).bytes_le)


class AppxPackageSettings(ctypes.Structure):
    _fields_ = [("force_zip32", wintypes.BOOL), ("hash_method", ctypes.c_void_p)]


def _check_hresult(result: int, operation: str) -> None:
    if result < 0:
        code = ctypes.c_uint32(result).value
        raise OSError(code, f"{operation} falhou (HRESULT 0x{code:08X}).")


def _com_method(
    interface: ctypes.c_void_p,
    index: int,
    restype: type[ctypes._SimpleCData],  # type: ignore[name-defined]
    *argtypes: object,
) -> object:
    vtable = ctypes.cast(interface, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    prototype = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
    return prototype(vtable[index])


def _release(interface: ctypes.c_void_p | None) -> None:
    if interface and interface.value:
        release = _com_method(interface, 2, ctypes.c_ulong)
        release(interface)


def _write_png(path: Path, width: int, height: int) -> None:
    blue = (23, 92, 167, 255)
    white = (255, 255, 255, 255)
    pixels = bytearray()
    left = max(2, width // 5)
    right = width - left
    top = max(2, height // 3)
    bottom = min(height - 2, top + max(2, height // 8))

    for y in range(height):
        pixels.append(0)
        for x in range(width):
            color = white if left <= x < right and top <= y < bottom else blue
            pixels.extend(color)

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return (
            struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
        )

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(pixels), level=9))
        + chunk(b"IEND", b"")
    )


def _compile_print_support_components(output: Path) -> None:
    windows = Path(os.environ.get("WINDIR", r"C:\Windows"))
    metadata = windows / "System32" / "WinMetadata"
    project = SOURCE_DIR / "Main" / "HefePdf.PrintSupport.Main.csproj"
    if not metadata.is_dir():
        raise RuntimeError("Os metadados WinRT do Windows não foram encontrados.")

    if DOTNET_BUILD_DIR.exists():
        resolved = DOTNET_BUILD_DIR.resolve()
        if resolved.parent != BUILD_DIR.resolve() or resolved.name != "print-support-dotnet":
            raise RuntimeError("Diretório temporário de build inválido.")
        shutil.rmtree(DOTNET_BUILD_DIR)
    DOTNET_BUILD_DIR.mkdir(parents=True)

    environment = os.environ.copy()
    environment["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1"
    environment["DOTNET_NOLOGO"] = "1"
    command = [
        "dotnet",
        "build",
        str(project),
        "--configuration",
        "Release",
        "--output",
        str(DOTNET_BUILD_DIR),
        "-p:Platform=x64",
        f"-p:CsWinRTWindowsMetadata={metadata}",
    ]
    try:
        subprocess.run(
            command,
            check=True,
            cwd=ROOT,
            env=environment,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "O SDK .NET 8 não foi encontrado. Instale-o com "
            "'winget install Microsoft.DotNet.SDK.8'."
        ) from exc

    required = [
        "HefePdf.PrintSupport.Main.exe",
        "HefePdf.PrintSupport.VirtualPrinter.dll",
        "WinRT.Host.dll",
        "WinRT.Host.runtimeconfig.json",
    ]
    missing = [name for name in required if not (DOTNET_BUILD_DIR / name).is_file()]
    if missing:
        raise RuntimeError(
            "O build WinRT não gerou os componentes esperados: " + ", ".join(missing)
        )

    shutil.copytree(
        DOTNET_BUILD_DIR,
        output,
        ignore=shutil.ignore_patterns("*.pdb", "*.xml"),
    )


def _generate_resource_index() -> None:
    config = BUILD_DIR / "print-support-priconfig.xml"
    environment = os.environ.copy()
    environment["WINAPP_CLI_TELEMETRY_OPTOUT"] = "1"
    commands = [
        [
            "winapp.exe",
            "tool",
            "--",
            "makepri",
            "createconfig",
            "/cf",
            str(config),
            "/dq",
            "pt-BR",
            "/pv",
            "10.0.0",
            "/o",
        ],
        [
            "winapp.exe",
            "tool",
            "--",
            "makepri",
            "new",
            "/pr",
            str(PACKAGE_DIR),
            "/cf",
            str(config),
            "/of",
            str(PACKAGE_DIR / "resources.pri"),
            "/mn",
            str(PACKAGE_DIR / "AppxManifest.xml"),
            "/o",
        ],
    ]
    try:
        for command in commands:
            subprocess.run(
                command,
                check=True,
                cwd=ROOT,
                env=environment,
                stdout=subprocess.DEVNULL,
            )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "O Windows App Development CLI não foi encontrado. Instale-o com "
            "'winget install Microsoft.WinAppCli'."
        ) from exc


def _open_stream(path: Path, mode: int, create: bool) -> ctypes.c_void_p:
    shlwapi = ctypes.OleDLL("shlwapi")
    shlwapi.SHCreateStreamOnFileEx.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.BOOL,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    shlwapi.SHCreateStreamOnFileEx.restype = HRESULT
    stream = ctypes.c_void_p()
    _check_hresult(
        shlwapi.SHCreateStreamOnFileEx(str(path), mode, 0, create, None, ctypes.byref(stream)),
        f"Abertura de {path.name}",
    )
    return stream


def _package_msix(source: Path, output: Path) -> None:
    ole32 = ctypes.OleDLL("ole32")
    urlmon = ctypes.OleDLL("urlmon")
    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    ole32.CoInitializeEx.restype = HRESULT
    ole32.CoCreateInstance.argtypes = [
        ctypes.POINTER(GUID),
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(GUID),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    ole32.CoCreateInstance.restype = HRESULT
    urlmon.CreateUri.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    urlmon.CreateUri.restype = HRESULT

    _check_hresult(ole32.CoInitializeEx(None, 2), "Inicialização COM")
    factory = ctypes.c_void_p()
    writer = ctypes.c_void_p()
    hash_uri = ctypes.c_void_p()
    output_stream = ctypes.c_void_p()
    try:
        clsid_factory = GUID.from_string("5842A140-FF9F-4166-8F5C-62F5B7B0C781")
        iid_factory = GUID.from_string("BEB94909-E451-438B-B5A7-D79E767B75D8")
        _check_hresult(
            ole32.CoCreateInstance(
                ctypes.byref(clsid_factory),
                None,
                CLSCTX_INPROC_SERVER,
                ctypes.byref(iid_factory),
                ctypes.byref(factory),
            ),
            "Criação do empacotador MSIX",
        )
        _check_hresult(
            urlmon.CreateUri(
                "http://www.w3.org/2001/04/xmlenc#sha256",
                0,
                0,
                ctypes.byref(hash_uri),
            ),
            "Criação do algoritmo de hash",
        )

        if output.exists():
            output.unlink()
        output_stream = _open_stream(output, STGM_WRITE_CREATE_SHARE_EXCLUSIVE, create=True)
        settings = AppxPackageSettings(True, hash_uri)
        create_writer = _com_method(
            factory,
            3,
            HRESULT,
            ctypes.c_void_p,
            ctypes.POINTER(AppxPackageSettings),
            ctypes.POINTER(ctypes.c_void_p),
        )
        _check_hresult(
            create_writer(
                factory,
                output_stream,
                ctypes.byref(settings),
                ctypes.byref(writer),
            ),
            "Criação do gravador MSIX",
        )

        add_payload = _com_method(
            writer,
            3,
            HRESULT,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            ctypes.c_int,
            ctypes.c_void_p,
        )
        content_types = {
            ".exe": "application/vnd.microsoft.portable-executable",
            ".dll": "application/vnd.microsoft.portable-executable",
            ".winmd": "application/vnd.ms-winmd",
            ".json": "application/json",
            ".png": "image/png",
            ".xml": "application/xml",
        }
        for path in sorted(source.rglob("*")):
            if not path.is_file() or path.name == "AppxManifest.xml":
                continue
            relative_name = str(path.relative_to(source)).replace("/", "\\")
            content_type = content_types.get(path.suffix.lower(), "application/octet-stream")
            input_stream = _open_stream(path, STGM_READ_SHARE_DENY_WRITE, create=False)
            try:
                _check_hresult(
                    add_payload(
                        writer,
                        relative_name,
                        content_type,
                        APPX_COMPRESSION_OPTION_NORMAL,
                        input_stream,
                    ),
                    f"Inclusão de {relative_name} no MSIX",
                )
            finally:
                _release(input_stream)

        manifest_stream = _open_stream(
            source / "AppxManifest.xml",
            STGM_READ_SHARE_DENY_WRITE,
            create=False,
        )
        try:
            close_writer = _com_method(writer, 4, HRESULT, ctypes.c_void_p)
            _check_hresult(
                close_writer(writer, manifest_stream),
                "Finalização do pacote MSIX",
            )
        finally:
            _release(manifest_stream)
    finally:
        _release(writer)
        _release(output_stream)
        _release(hash_uri)
        _release(factory)
        ole32.CoUninitialize()


def build() -> Path:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    resolved_package_dir = PACKAGE_DIR.resolve()
    if (
        PACKAGE_DIR.exists()
        and resolved_package_dir.parent == BUILD_DIR.resolve()
        and resolved_package_dir.name == "print-support-package"
    ):
        shutil.rmtree(PACKAGE_DIR)
    (PACKAGE_DIR / "Assets").mkdir(parents=True)
    (PACKAGE_DIR / "Config").mkdir(parents=True)
    component_dir = PACKAGE_DIR / "HefePdf.PrintSupport.Main"

    shutil.copy2(SOURCE_DIR / "AppxManifest.xml", PACKAGE_DIR / "AppxManifest.xml")
    shutil.copytree(SOURCE_DIR / "Strings", PACKAGE_DIR / "Strings")
    _write_png(PACKAGE_DIR / "Assets" / "Square44x44Logo.png", 44, 44)
    _write_png(PACKAGE_DIR / "Assets" / "Square150x150Logo.png", 150, 150)
    _write_png(PACKAGE_DIR / "Assets" / "StoreLogo.png", 50, 50)
    shutil.copy2(
        SOURCE_DIR / "PrinterCapabilities.xml",
        PACKAGE_DIR / "Config" / "PrinterCapabilities.xml",
    )
    _compile_print_support_components(component_dir)
    _generate_resource_index()
    _package_msix(PACKAGE_DIR, OUTPUT_PACKAGE)
    return OUTPUT_PACKAGE


if __name__ == "__main__":
    try:
        package = build()
    except Exception as exc:
        print(f"Falha ao gerar a impressora virtual: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(f"Pacote da impressora virtual criado: {package}")
