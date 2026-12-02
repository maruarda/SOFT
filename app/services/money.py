"""Conversão e formatação de valores monetários em centavos inteiros."""

import re
from decimal import Decimal, InvalidOperation

MIN_CENTS = 1
MAX_CENTS = 10_000_000  # R$ 100.000,00

_VALOR = re.compile(r"^\d{1,6}([.,]\d{1,2})?$")


class MoneyError(ValueError):
    """Valor monetário inválido; a mensagem pode ser exibida ao usuário."""


def parse_cents(texto: str) -> int:
    """Converte "1234,56" ou "1234.56" em centavos. Sem separador de milhar."""
    bruto = (texto or "").strip()
    if not _VALOR.fullmatch(bruto):
        raise MoneyError("Informe um valor como 25,90 (até duas casas decimais, sem pontos de milhar).")
    try:
        valor = Decimal(bruto.replace(",", "."))
    except InvalidOperation as exc:  # pragma: no cover - a regex já impede
        raise MoneyError("Valor inválido.") from exc
    centavos = int(valor * 100)
    if centavos < MIN_CENTS:
        raise MoneyError("O valor deve ser maior que zero.")
    if centavos > MAX_CENTS:
        raise MoneyError("O valor máximo é R$ 100.000,00.")
    return centavos


def format_brl(centavos: int, signed: bool = False) -> str:
    """Formata centavos como "R$ 1.234,56"; com signed, usa + e − (U+2212)."""
    centavos = int(centavos or 0)
    sinal = ""
    if signed and centavos > 0:
        sinal = "+"
    elif centavos < 0:
        sinal = "−"
    inteiro, resto = divmod(abs(centavos), 100)
    milhar = f"{inteiro:,}".replace(",", ".")
    return f"{sinal}R$ {milhar},{resto:02d}"
