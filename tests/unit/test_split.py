"""Rateio igualitário (IT03)."""

import random

import pytest

from app.services.split import dividir_igualmente


def test_exemplo_da_spec():
    assert dividir_igualmente(10_000, [1, 2, 3]) == {1: 3334, 2: 3333, 3: 3333}


def test_sobra_vai_para_menores_ids_independente_da_ordem():
    assert dividir_igualmente(10_000, [3, 1, 2]) == {1: 3334, 2: 3333, 3: 3333}
    assert dividir_igualmente(5, [9, 4, 7]) == {4: 2, 7: 2, 9: 1}


def test_um_participante_recebe_tudo():
    assert dividir_igualmente(1234, [42]) == {42: 1234}


def test_divisao_exata():
    assert dividir_igualmente(900, [1, 2, 3]) == {1: 300, 2: 300, 3: 300}


@pytest.mark.parametrize(("total", "ids"), [(0, [1]), (-10, [1]), (100, []), (100, [1, 1])])
def test_entradas_invalidas(total, ids):
    with pytest.raises(ValueError):
        dividir_igualmente(total, ids)


def test_soma_sempre_igual_ao_total():
    gerador = random.Random(2026)  # noqa: S311 — só gera casos de teste reprodutíveis, sem uso criptográfico
    for _ in range(500):
        n = gerador.randint(1, 20)
        ids = gerador.sample(range(1, 1000), n)
        total = gerador.randint(n, 10_000_000)
        cotas = dividir_igualmente(total, ids)
        assert sum(cotas.values()) == total
        assert max(cotas.values()) - min(cotas.values()) <= 1
