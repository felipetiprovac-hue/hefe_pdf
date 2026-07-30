from __future__ import annotations

import re

_INVALID_AFFIX_PATTERN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_MAX_AFFIX_LENGTH = 40
_MAX_OUTPUT_STEM_LENGTH = 120


def normalize_output_affix(value: str, *, label: str) -> str:
    """Validate an optional file-name prefix or suffix."""

    normalized = str(value).strip()
    if not normalized:
        return ""
    if _INVALID_AFFIX_PATTERN.search(normalized) is not None:
        raise ValueError(f"O {label} contém caracteres inválidos para um nome de arquivo.")
    if normalized.endswith((".", " ")):
        raise ValueError(f"O {label} não pode terminar com ponto ou espaço.")
    if len(normalized) > _MAX_AFFIX_LENGTH:
        raise ValueError(f"O {label} deve ter no máximo {_MAX_AFFIX_LENGTH} caracteres.")
    return normalized


def build_output_stem(
    base_stem: str,
    *,
    prefix: str = "",
    suffix: str = "",
) -> str:
    """Apply validated affixes while retaining part of the original base name."""

    normalized_prefix = normalize_output_affix(prefix, label="prefixo")
    normalized_suffix = normalize_output_affix(suffix, label="sufixo")
    available = _MAX_OUTPUT_STEM_LENGTH - len(normalized_prefix) - len(normalized_suffix)
    if available < 1:
        raise ValueError("Prefixo e sufixo deixam o nome base sem espaço disponível.")
    bounded_base = str(base_stem)[:available].rstrip(". ")
    if not bounded_base:
        bounded_base = "documento"[:available]
    return f"{normalized_prefix}{bounded_base}{normalized_suffix}"
