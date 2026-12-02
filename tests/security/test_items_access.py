"""Itens: SE01 (acesso), SE02 (valores do servidor), SE04 (XSS)."""

import pytest
from sqlalchemy import func, select

from app.models import Item, ItemShare, RachaMember
from tests.conftest import criar_racha, lancar_item, tornar_amigos

pytestmark = pytest.mark.security


def _contar(db, modelo):
    return db.session.scalar(select(func.count()).select_from(modelo))


def test_se01_nao_membro_nao_lanca_item(pessoas, db):
    ana, _ = pessoas["ana"]
    eva, eva_id = pessoas["eva"]
    racha_id = criar_racha(ana)
    assert eva.get(f"/rachas/{racha_id}/itens/novo").status_code == 404
    assert lancar_item(eva, racha_id, "X", "10", eva_id, [eva_id]).status_code == 404
    assert _contar(db, Item) == 0


def test_se02_participante_estranho_e_recusado(pessoas, db):
    """Eva não é amiga da Ana nem membro: incluí-la pelo POST não pode colocá-la no racha."""
    ana, ana_id = pessoas["ana"]
    _, eva_id = pessoas["eva"]
    racha_id = criar_racha(ana)
    resp = lancar_item(ana, racha_id, "Carne", "10", ana_id, [ana_id, eva_id])
    assert resp.status_code == 200
    assert _contar(db, Item) == 0
    membros = set(db.session.scalars(select(RachaMember.user_id).where(RachaMember.racha_id == racha_id)))
    assert eva_id not in membros


def test_se02_pagador_estranho_e_recusado(pessoas, db):
    ana, ana_id = pessoas["ana"]
    _, eva_id = pessoas["eva"]
    racha_id = criar_racha(ana)
    lancar_item(ana, racha_id, "Carne", "10", eva_id, [ana_id])
    assert _contar(db, Item) == 0


def test_se02_cotas_e_total_enviados_pelo_navegador_sao_ignorados(pessoas, db):
    ana, ana_id = pessoas["ana"]
    _, bia_id = pessoas["bia"]
    tornar_amigos(ana, bia_id)
    racha_id = criar_racha(ana)
    ana.post(
        f"/rachas/{racha_id}/itens/novo",
        data={
            "name": "Carne", "valor": "100,00", "payer_id": str(ana_id),
            "participants": [str(ana_id), str(bia_id)],
            # Campos que o formulário não tem: devem ser ignorados.
            "total_cents": "1", "amount_cents": "1", "racha_id": "999", f"cota_{bia_id}": "1",
        },
    )
    item = db.session.scalars(select(Item)).one()
    assert item.total_cents == 10_000 and item.racha_id == racha_id
    cotas = dict(db.session.execute(select(ItemShare.user_id, ItemShare.amount_cents)).all())
    assert cotas == {ana_id: 5000, bia_id: 5000}


def test_se04_nome_do_item_escapado(pessoas):
    ana, ana_id = pessoas["ana"]
    racha_id = criar_racha(ana)
    lancar_item(ana, racha_id, "<script>alert(1)</script>", "10", ana_id, [ana_id])
    html = ana.get(f"/rachas/{racha_id}").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
