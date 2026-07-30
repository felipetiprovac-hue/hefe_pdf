from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "print_support" / "AppxManifest.xml"
FOUNDATION = "http://schemas.microsoft.com/appx/manifest/foundation/windows10"
PRINT_SUPPORT = "http://schemas.microsoft.com/appx/manifest/printsupport/windows10"
PRINT_SUPPORT_V2 = "http://schemas.microsoft.com/appx/manifest/printsupport/windows10/2"


def test_manifest_registers_virtual_printer_and_validation_extension() -> None:
    root = ElementTree.parse(MANIFEST).getroot()
    application = root.find(f".//{{{FOUNDATION}}}Application")
    assert application is not None
    extensions = list(application)
    serialized = "\n".join(ElementTree.tostring(item, encoding="unicode") for item in extensions)

    assert "windows.printSupportExtension" in serialized
    assert "windows.printSupportVirtualPrinterWorkflow" in serialized
    assert "HefePdf.PrintSupport.VirtualPrinter.PsaExtensionTask" in serialized
    assert "HefePdf.PrintSupport.VirtualPrinter.PsaVirtualPrinterTask" in serialized


def test_virtual_printer_uses_oxps_without_save_as_dialog() -> None:
    root = ElementTree.parse(MANIFEST).getroot()
    printer = root.find(f".//{{{PRINT_SUPPORT_V2}}}PrintSupportVirtualPrinter")

    assert printer is not None
    assert printer.attrib["PreferredInputFormat"] == "application/oxps"
    assert printer.attrib["DisplayName"].startswith("ms-resource:")
    assert "OutputFileTypes" not in printer.attrib


def test_manifest_registers_managed_winrt_host() -> None:
    root = ElementTree.parse(MANIFEST).getroot()
    server = root.find(f".//{{{FOUNDATION}}}InProcessServer")

    assert server is not None
    path = server.find(f"{{{FOUNDATION}}}Path")
    assert path is not None
    assert path.text == r"HefePdf.PrintSupport.Main\WinRT.Host.dll"
    classes = server.findall(f"{{{FOUNDATION}}}ActivatableClass")
    assert {item.attrib["ActivatableClassId"] for item in classes} == {
        "HefePdf.PrintSupport.VirtualPrinter.PsaExtensionTask",
        "HefePdf.PrintSupport.VirtualPrinter.PsaVirtualPrinterTask",
    }


def test_cswinrt_dependency_is_pinned_and_locked() -> None:
    project = (
        ROOT / "print_support" / "VirtualPrinter" / "HefePdf.PrintSupport.VirtualPrinter.csproj"
    )
    project_source = project.read_text(encoding="utf-8")
    lock_source = project.with_name("packages.lock.json").read_text(encoding="utf-8")

    assert 'Include="Microsoft.Windows.CsWinRT" Version="2.2.0"' in project_source
    assert '"resolved": "2.2.0"' in lock_source
