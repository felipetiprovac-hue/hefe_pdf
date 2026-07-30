from __future__ import annotations

import pytest

from hefe_pdf.services.output_naming import build_output_stem, normalize_output_affix


def test_output_affixes_are_optional_and_applied_around_base_name() -> None:
    assert normalize_output_affix("", label="prefixo") == ""
    assert (
        build_output_stem("relatorio", prefix="cliente_", suffix="_revisado")
        == "cliente_relatorio_revisado"
    )


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("pasta/nome", "caracteres inválidos"),
        ("nome?", "caracteres inválidos"),
        ("final.", "não pode terminar"),
        ("x" * 41, "no máximo 40"),
    ],
)
def test_output_affix_rejects_unsafe_or_excessive_values(value: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        normalize_output_affix(value, label="prefixo")
