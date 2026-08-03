from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HeaderFooterConfig:
    """Stores active configuration of header and footer applied to a document session."""

    header_text: str = ""
    footer_text: str = ""
    header_alignment: str = "center"
    footer_alignment: str = "center"
    scope: str = "all"
    range_text: str = ""
    font_name: str = "Helvetica"
    font_size: int = 10
    color: str = "#1A2430"

    @property
    def has_content(self) -> bool:
        return bool(self.header_text.strip() or self.footer_text.strip())
