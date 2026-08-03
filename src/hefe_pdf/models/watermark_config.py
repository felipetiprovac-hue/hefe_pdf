from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TextWatermarkConfig:
    """Stores active configuration of text watermark applied to a document session."""

    text: str = ""

    @property
    def has_content(self) -> bool:
        return bool(self.text.strip())
