import pytest

from app.services.money import MoneyError, format_brl, parse_cents


@pytest.mark.parametrize(
    ("texto", "centavos"),
    [("10", 1000), ("10,5", 1050), ("10.50", 1050), ("0,01", 1), (" 25,90 ", 2590), ("100000", 10_000_000)],
)
def test_parse_valido(texto, centavos):
    assert parse_cents(texto) == centavos


@pytest.mark.parametrize(
    "texto", ["", "abc", "0", "0,00", "1.000,00", "0,001", "-5", "100000,01", "1e3", "10,", ",5", "NaN"]
)
def test_parse_invalido(texto):
    with pytest.raises(MoneyError):
        parse_cents(texto)


@pytest.mark.parametrize(
    ("centavos", "signed", "texto"),
    [
        (0, False, "R$ 0,00"),
        (123456, False, "R$ 1.234,56"),
        (6666, True, "+R$ 66,66"),
        (-3333, True, "−R$ 33,33"),
        (0, True, "R$ 0,00"),
    ],
)
def test_format_brl(centavos, signed, texto):
    assert format_brl(centavos, signed=signed) == texto
