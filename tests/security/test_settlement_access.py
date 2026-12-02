"""Acertos: SE01 (acesso), SE02 (valor do servidor), SE15 (operação única)."""

import pytest
from sqlalchemy import func, select

from app.models import Settlement
from tests.conftest import confirmar, criar_racha, lancar_item, operacao_do_formulario, tornar_amigos

pytestmark = pytest.mark.security


def _acertos(db):
    return db.session.scalar(select(func.count()).select_from(Settlement))


@pytest.fixture()
def racha_ana_bia(pessoas):
    ana, ana_id = pessoas["ana"]
    _, bia_id = pessoas["bia"]
    tornar_amigos(ana, bia_id)
    racha_id = criar_racha(ana)
    lancar_item(ana, racha_id, "Carne", "100,00", ana_id, [ana_id, bia_id])
    return racha_id, ana_id, bia_id


def test_se01_nao_membro_nao_ve_membro_nem_confirma(racha_ana_bia, pessoas, db):
    racha_id, ana_id, bia_id = racha_ana_bia
    eva, _ = pessoas["eva"]
    assert eva.get(f"/rachas/{racha_id}/membros/{bia_id}").status_code == 404
    resp, _ = confirmar(eva, racha_id, bia_id, "11111111-1111-4111-8111-111111111111")
    assert resp.status_code == 404
    assert _acertos(db) == 0


def test_se01_pagina_de_quem_nao_e_membro_404(racha_ana_bia, pessoas):
    racha_id, *_ = racha_ana_bia
    ana, _ = pessoas["ana"]
    _, eva_id = pessoas["eva"]
    assert ana.get(f"/rachas/{racha_id}/membros/{eva_id}").status_code == 404
    resp, _ = confirmar(ana, racha_id, eva_id, "22222222-2222-4222-8222-222222222222")
    assert resp.status_code == 404


def test_se02_valor_enviado_pelo_navegador_e_ignorado(racha_ana_bia, pessoas, db):
    racha_id, _, bia_id = racha_ana_bia
    ana, _ = pessoas["ana"]
    operacao = operacao_do_formulario(ana, racha_id, bia_id)
    ana.post(
        f"/rachas/{racha_id}/acertos",
        data={"debtor_user_id": str(bia_id), "operation_id": operacao, "amount_cents": "999999"},
    )
    assert db.session.scalars(select(Settlement.amount_cents)).one() == 5000


def test_se15_operacao_invalida_ou_de_outro_racha(racha_ana_bia, pessoas, db):
    racha_id, ana_id, bia_id = racha_ana_bia
    ana, _ = pessoas["ana"]
    resp, _ = confirmar(ana, racha_id, bia_id, "nao-e-um-uuid-de-36-caracteres-xxxxx")
    assert resp.status_code == 302 and _acertos(db) == 0
    _, operacao = confirmar(ana, racha_id, bia_id)
    assert _acertos(db) == 1
    outro = criar_racha(ana, "Outro")
    lancar_item(ana, outro, "Pão", "10,00", ana_id, [ana_id, bia_id])
    confirmar(ana, outro, bia_id, operacao)  # reaproveitar a operação em outro racha
    assert _acertos(db) == 1


def test_se15_mesma_operacao_unica_no_banco(racha_ana_bia, pessoas, db):
    racha_id, ana_id, bia_id = racha_ana_bia
    operacao = "33333333-3333-4333-8333-333333333333"
    db.session.add(Settlement(racha_id=racha_id, debtor_user_id=bia_id, creditor_user_id=ana_id,
                              amount_cents=1, confirmed_by_user_id=ana_id, operation_id=operacao))
    db.session.commit()
    db.session.add(Settlement(racha_id=racha_id, debtor_user_id=bia_id, creditor_user_id=ana_id,
                              amount_cents=1, confirmed_by_user_id=ana_id, operation_id=operacao))
    with pytest.raises(Exception, match="UNIQUE"):
        db.session.commit()
    db.session.rollback()


def test_r1_revalidacao_desfaz_acerto_que_passa_do_saldo(racha_ana_bia, pessoas, db, monkeypatch):
    """Simula a corrida: o valor lido antes de gravar já não vale (outro envio registrou antes)."""
    racha_id, _, bia_id = racha_ana_bia
    ana, _ = pessoas["ana"]
    operacao = operacao_do_formulario(ana, racha_id, bia_id)
    monkeypatch.setattr("app.services.settlement_service.receivable_amount", lambda *_args: 9_000)
    resp, _ = confirmar(ana, racha_id, bia_id, operacao)
    assert resp.status_code == 302
    db.session.expire_all()
    assert _acertos(db) == 0
