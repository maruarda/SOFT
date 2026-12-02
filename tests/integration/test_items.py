"""Itens: IT01–IT03, IT07, RA03 e transação atômica (SE15)."""

import pytest
from sqlalchemy import func, select

from app.models import FECHADO, Item, ItemShare, Racha, RachaMember
from tests.conftest import criar_racha, lancar_item, tornar_amigos


def _contar(db, modelo):
    return db.session.scalar(select(func.count()).select_from(modelo))


def _membros(db, racha_id):
    return set(db.session.scalars(select(RachaMember.user_id).where(RachaMember.racha_id == racha_id)))


def _cotas(db, item_id):
    linhas = db.session.execute(select(ItemShare.user_id, ItemShare.amount_cents).where(ItemShare.item_id == item_id))
    return dict(linhas.all())


@pytest.fixture()
def cenario(pessoas):
    """Ana tem Bia e Caio como amigos e um racha aberto só com ela."""
    ana, ana_id = pessoas["ana"]
    _, bia_id = pessoas["bia"]
    _, caio_id = pessoas["caio"]
    tornar_amigos(ana, bia_id, caio_id)
    racha_id = criar_racha(ana, "Churrasco")
    return ana, racha_id, ana_id, bia_id, caio_id


def test_c3_cem_reais_para_tres(cenario, db):
    ana, racha_id, ana_id, bia_id, caio_id = cenario
    resp = lancar_item(ana, racha_id, "Carne", "100,00", ana_id, [ana_id, bia_id, caio_id])
    assert resp.status_code == 302 and resp.headers["Location"].endswith(f"/rachas/{racha_id}?aba=itens")
    item = db.session.scalars(select(Item)).one()
    assert item.total_cents == 10_000 and item.payer_user_id == ana_id
    assert _cotas(db, item.id) == {ana_id: 3334, bia_id: 3333, caio_id: 3333}
    assert _membros(db, racha_id) == {ana_id, bia_id, caio_id}


def test_item_aparece_no_detalhe_com_total(cenario):
    ana, racha_id, ana_id, bia_id, caio_id = cenario
    lancar_item(ana, racha_id, "Carne", "100,00", ana_id, [ana_id, bia_id])
    lancar_item(ana, racha_id, "Bebidas", "25,50", bia_id, [bia_id, caio_id])
    html = ana.get(f"/rachas/{racha_id}").get_data(as_text=True)
    assert "Carne" in html and "Bebidas" in html
    assert "R$ 125,50" in html
    assert "Pago por Bia Lima" in html and "dividido por 2 pessoas" in html


def test_novo_membro_passa_a_ver_o_racha(cenario, pessoas):
    ana, racha_id, ana_id, bia_id, _ = cenario
    bia, _ = pessoas["bia"]
    assert bia.get(f"/rachas/{racha_id}").status_code == 404
    lancar_item(ana, racha_id, "Carne", "50", ana_id, [ana_id, bia_id])
    assert bia.get(f"/rachas/{racha_id}").status_code == 200


def test_pagador_fora_da_divisao_vira_membro(cenario, db):
    ana, racha_id, ana_id, bia_id, caio_id = cenario
    lancar_item(ana, racha_id, "Gasolina", "90", caio_id, [ana_id, bia_id])
    item = db.session.scalars(select(Item)).one()
    assert item.payer_user_id == caio_id
    assert _cotas(db, item.id) == {ana_id: 4500, bia_id: 4500}
    assert caio_id in _membros(db, racha_id)


def test_membro_nao_amigo_pode_ser_escolhido(cenario, pessoas, db):
    """Bia entra no racha pela Ana; depois Bia lança item com Caio, que é membro mas não é amigo dela."""
    ana, racha_id, ana_id, bia_id, caio_id = cenario
    bia, _ = pessoas["bia"]
    lancar_item(ana, racha_id, "Carne", "30", ana_id, [ana_id, bia_id, caio_id])
    resp = lancar_item(bia, racha_id, "Gelo", "10", bia_id, [bia_id, caio_id])
    assert resp.status_code == 302
    assert _contar(db, Item) == 2


def test_formulario_get_tem_padroes(cenario):
    ana, racha_id, ana_id, *_ = cenario
    html = ana.get(f"/rachas/{racha_id}/itens/novo").get_data(as_text=True)
    assert f'<option selected value="{ana_id}">' in html
    assert "novo no racha" in html
    assert "passarão a ver este racha" in html


@pytest.mark.parametrize(
    ("campos", "mensagem"),
    [
        ({"nome": ""}, "Dê um nome ao item"),
        ({"valor": "abc"}, "Informe um valor como 25,90"),
        ({"valor": "0"}, "maior que zero"),
        ({"valor": "1.000,00"}, "sem pontos de milhar"),
        ({"valor": "0,02"}, "pelo menos R$ 0,01 por participante"),
        ({"participantes": []}, "Marque ao menos uma pessoa"),
    ],
)
def test_entradas_invalidas_nao_gravam_nada(cenario, db, campos, mensagem):
    ana, racha_id, ana_id, bia_id, caio_id = cenario
    dados = {"nome": "Carne", "valor": "100,00", "pagador": ana_id, "participantes": [ana_id, bia_id, caio_id]}
    dados.update(campos)
    resp = lancar_item(ana, racha_id, dados["nome"], dados["valor"], dados["pagador"], dados["participantes"])
    assert resp.status_code == 200
    assert mensagem in resp.get_data(as_text=True)
    assert _contar(db, Item) == 0 and _contar(db, ItemShare) == 0
    assert _membros(db, racha_id) == {ana_id}


def test_racha_fechado_nao_aceita_item(cenario, db):
    ana, racha_id, ana_id, *_ = cenario
    db.session.get(Racha, racha_id).status = FECHADO
    db.session.commit()
    assert ana.get(f"/rachas/{racha_id}/itens/novo").status_code == 302
    lancar_item(ana, racha_id, "Carne", "10", ana_id, [ana_id])
    assert _contar(db, Item) == 0
    assert "Novo item" not in ana.get(f"/rachas/{racha_id}").get_data(as_text=True)


def test_falha_no_meio_nao_deixa_dados_parciais(cenario, app, db, monkeypatch):
    """Se a gravação das cotas falhar, nem item nem novos membros ficam no banco (SE15)."""
    ana, racha_id, ana_id, bia_id, caio_id = cenario
    app.config["PROPAGATE_EXCEPTIONS"] = False

    def explodir(*_args, **_kwargs):
        raise RuntimeError("falha simulada ao gravar cotas")

    monkeypatch.setattr("app.services.item_service.ItemShare", explodir)
    resp = lancar_item(ana, racha_id, "Carne", "100,00", ana_id, [ana_id, bia_id, caio_id])
    assert resp.status_code == 500
    db.session.expire_all()
    assert _contar(db, Item) == 0
    assert _membros(db, racha_id) == {ana_id}
