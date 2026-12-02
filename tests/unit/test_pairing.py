"""Pareamento determinístico de saldos usado no resumo (SPEC-resumo-pessoal)."""

from app.services.balance_service import pair_balances


def test_exemplo_da_spec():
    assert pair_balances({1: 6666, 2: -3333, 3: -3333}) == [(2, 1, 3333), (3, 1, 3333)]


def test_empate_resolvido_pelo_menor_id():
    assert pair_balances({5: 100, 4: 100, 9: -200}) == [(9, 4, 100), (9, 5, 100)]


def test_varios_credores_e_devedores_somam_certo():
    saldos = {1: 500, 2: 300, 3: -450, 4: -350}
    pares = pair_balances(saldos)
    recebido = {}
    pago = {}
    for devedor, credor, valor in pares:
        assert valor > 0
        recebido[credor] = recebido.get(credor, 0) + valor
        pago[devedor] = pago.get(devedor, 0) + valor
    assert recebido == {1: 500, 2: 300}
    assert pago == {3: 450, 4: 350}


def test_tudo_quitado_nao_gera_pares():
    assert pair_balances({1: 0, 2: 0}) == []
    assert pair_balances({}) == []
