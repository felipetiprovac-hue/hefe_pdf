from __future__ import annotations

import os
from pathlib import Path

import pytest
from pypdf import PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def create_pdf(path: Path, page_count: int = 3, *, title: str = "Documento sintético") -> Path:
    canvas = Canvas(str(path), pagesize=A4, pageCompression=0)
    canvas.setTitle(title)
    for page_number in range(1, page_count + 1):
        canvas.drawString(72, 780, f"Página sintética {page_number}")
        canvas.showPage()
    canvas.save()
    return path


@pytest.fixture
def sample_pdf(tmp_path: Path) -> Path:
    return create_pdf(tmp_path / "relatório sintético.pdf")


@pytest.fixture
def single_page_pdf(tmp_path: Path) -> Path:
    return create_pdf(tmp_path / "uma página.pdf", page_count=1)


@pytest.fixture
def corrupt_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "corrompido.pdf"
    path.write_bytes(b"%PDF-1.7\nconteudo-invalido")
    return path


@pytest.fixture
def encrypted_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "protegido.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.encrypt("segredo-de-teste")
    with path.open("wb") as stream:
        writer.write(stream)
    return path
