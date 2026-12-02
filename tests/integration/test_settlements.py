"""Saldos, detalhe de consumo e confirmação de recebimento: FI01–FI05."""

import pytest
from sqlalchemy import func, select

from app.models import FECHADO, Racha, Settlement
from app.services import balance_service
from tests.conftest import confirmar, criar_racha, lancar_item, operacao_do_formulario, tornar_amigos


def _acertos(db):
    return db.session.scalar(select(func.count()).select_from(Settlement))


@pytest.fixture()
def churrasco(pessoas):
    """Ana paga R$ 100,00 de carne dividida por Ana, Bia e Caio."""
    ana, ana_id = pessoas["ana"]
    _, bia_id = pessoas["bia"]
    _, caio_id = pessoas["caio"]
    tornar_amigos(ana, bia_id, caio_id)
    racha_id = criar_racha(ana, "Churrasco")
    lancar_item(ana, racha_id, "Carne", "100,00", ana_id, [ana_id, bia_id, caio_id])
    return racha_id, ana_id, bia_id, caio_id


def test_fi01_saldos_e_soma_zero(churrasco, db):
    racha_id, ana_id, bia_id, caio_id = churrasco
    saldos = balance_service.balance_map(racha_id)
    assert saldos == {ana_id: 6666, bia_id: -3333, caio_id: -3333}
    assert sum(saldos.values()) == 0


def test_fi01_varios_pagadores(churrasco, pessoas, db):
    racha_id, ana_id, bia_id, caio_id = churrasco
    bia, _ = pessoas["bia"]
    lancar_item(bia, racha_id, "Bebidas", "30,00", bia_id, [bia_id, caio_id])
    saldos = balance_service.balance_map(racha_id)
    assert saldos == {ana_id: 6666, bia_id: -3333 + 1500, caio_id: -3333 - 1500}
    assert sum(saldos.values()) == 0


def test_aba_saldos_mostra_valores_e_rotulos(churrasco, pessoas):
    racha_id, *_ = churrasco
    ana, _ = pessoas["ana"]
    html = ana.get(f"/rachas/{racha_id}?aba=saldos").get_data(as_text=True)
    assert "+R$ 66,66" in html and "−R$ 33,33" in html
    assert "recebe" in html and "deve" in html


def test_fi02_detalhe_de_consumo(churrasco, pessoas):
    racha_id, _, bia_id, _ = churrasco
    ana, _ = pessoas["ana"]
    html = ana.get(f"/rachas/{racha_id}/membros/{bia_id}").get_data(as_text=True)
    assert "Bia Lima" in html and "Carne" in html and "R$ 33,33" in html
    assert "Pago por" in html and "Ana Souza" in html


def test_c4_ana_confirma_recebimento_de_bia(churrasco, pessoas, db):
    racha_id, ana_id, bia_id, caio_id = churrasco
    ana, _ = pessoas["ana"]
    resp, _ = confirmar(ana, racha_id, bia_id)
    assert resp.status_code == 302 and resp.headers["Location"].endswith("aba=saldos")
    acerto = db.session.scalars(select(Settlement)).one()
    assert (acerto.debtor_user_id, acerto.creditor_user_id, acerto.amount_cents) == (bia_id, ana_id, 3333)
    assert acerto.confirmed_by_user_id == ana_id
    assert balance_service.balance_map(racha_id) == {ana_id: 3333, bia_id: 0, caio_id: -3333}
    html = ana.get(f"/rachas/{racha_id}?aba=saldos").get_data(as_text=True)
    assert "Recebimento de R$ 33,33 de Bia Lima registrado." in html
    assert "quitado" in html


def test_fi04_reenvio_nao_desconta_duas_vezes(churrasco, pessoas, db):
    racha_id, ana_id, bia_id, _ = churrasco
    ana, _ = pessoas["ana"]
    operacao = operacao_do_formulario(ana, racha_id, bia_id)
    for _ in range(3):
        resp, _ = confirmar(ana, racha_id, bia_id, operacao)
        assert resp.status_code == 302
    assert _acertos(db) == 1
    assert balance_service.balance_map(racha_id)[bia_id] == 0


def test_fi04_valor_limitado_ao_menor_lado(pessoas, db):
    """Bia deve 10 a Ana e 0 ao resto; Ana tem 10 a receber → confirma só 10 mesmo devendo mais a outros."""
    ana, ana_id = pessoas["ana"]
    _, bia_id = pessoas["bia"]
    tornar_amigos(ana, bia_id)
    racha_id = criar_racha(ana)
    lancar_item(ana, racha_id, "Pão", "20,00", ana_id, [ana_id, bia_id])
    confirmar(ana, racha_id, bia_id)
    assert db.session.scalars(select(Settlement.amount_cents)).one() == 1000


def test_fi04_devedor_nao_pode_confirmar(churrasco, pessoas, db):
    racha_id, ana_id, *_ = churrasco
    bia, _ = pessoas["bia"]
    html = bia.get(f"/rachas/{racha_id}/membros/{ana_id}").get_data(as_text=True)
    assert "Confirmar recebimento" not in html
    resp, _ = confirmar(bia, racha_id, ana_id)
    assert resp.status_code == 302
    assert _acertos(db) == 0


def test_fi04_credor_nao_confirma_de_quem_esta_quitado(churrasco, pessoas, db):
    racha_id, _, bia_id, _ = churrasco
    ana, _ = pessoas["ana"]
    confirmar(ana, racha_id, bia_id)
    assert "Confirmar recebimento" not in ana.get(f"/rachas/{racha_id}/membros/{bia_id}").get_data(as_text=True)
    confirmar(ana, racha_id, bia_id)  # nova operação, mas Bia já está quitada
    assert _acertos(db) == 1


def test_fi05_racha_fechado_aceita_recebimento(churrasco, pessoas, db):
    racha_id, _, bia_id, _ = churrasco
    ana, _ = pessoas["ana"]
    db.session.get(Racha, racha_id).status = FECHADO
    db.session.commit()
    resp, _ = confirmar(ana, racha_id, bia_id)
    assert resp.status_code == 302
    assert _acertos(db) == 1


def test_aviso_de_itens_bloqueados_apos_acerto(churrasco, pessoas):
    racha_id, _, bia_id, _ = churrasco
    ana, _ = pessoas["ana"]
    assert "não podem mais ser editados" not in ana.get(f"/rachas/{racha_id}").get_data(as_text=True)
    confirmar(ana, racha_id, bia_id)
    assert "não podem mais ser editados" in ana.get(f"/rachas/{racha_id}").get_data(as_text=True)


def test_painel_mostra_a_receber_e_a_pagar(churrasco, pessoas):
    racha_id, _, bia_id, _ = churrasco
    ana, _ = pessoas["ana"]
    bia, _ = pessoas["bia"]
    painel_ana = ana.get("/painel").get_data(as_text=True)
    assert "A receber" in painel_ana and "R$ 66,66" in painel_ana
    assert "R$ 33,33" in bia.get("/painel").get_data(as_text=True)
    confirmar(ana, racha_id, bia_id)
    assert "R$ 33,33" in ana.get("/painel").get_data(as_text=True)
