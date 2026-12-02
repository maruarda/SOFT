"""Etapa 5: perfil (RE02–RE04), editar/excluir item (IT05, IT06), fechar/excluir racha (RA05, RA06)."""

import pytest
from sqlalchemy import func, select

from app.models import ABERTO, FECHADO, Item, ItemShare, Racha, RachaMember, Settlement
from app.services import balance_service
from tests.conftest import confirmar, criar_racha, lancar_item, tornar_amigos


def _contar(db, modelo):
    return db.session.scalar(select(func.count()).select_from(modelo))


@pytest.fixture()
def churrasco(pessoas, db):
    """Ana paga R$ 100,00 de carne para Ana, Bia e Caio."""
    ana, ana_id = pessoas["ana"]
    _, bia_id = pessoas["bia"]
    _, caio_id = pessoas["caio"]
    tornar_amigos(ana, bia_id, caio_id)
    racha_id = criar_racha(ana, "Churrasco")
    lancar_item(ana, racha_id, "Carne", "100,00", ana_id, [ana_id, bia_id, caio_id])
    item_id = db.session.scalars(select(Item.id)).one()
    db.session.rollback()
    return racha_id, item_id, ana_id, bia_id, caio_id


# ---------- Perfil ----------

def test_perfil_lista_a_receber_e_a_pagar(churrasco, pessoas):
    racha_id, _, ana_id, bia_id, caio_id = churrasco
    ana, _ = pessoas["ana"]
    bia, _ = pessoas["bia"]
    html_ana = ana.get("/perfil").get_data(as_text=True)
    assert "Bia Lima" in html_ana and "Caio Rocha" in html_ana and "+R$ 33,33" in html_ana
    assert "Nada a pagar" in html_ana
    html_bia = bia.get("/perfil").get_data(as_text=True)
    assert "Ana Souza" in html_bia and "−R$ 33,33" in html_bia and "Nada a receber" in html_bia
    assert f"/rachas/{racha_id}/membros/{ana_id}" in html_bia


def test_perfil_vazio_e_sem_parametro_de_usuario(pessoas):
    eva, _ = pessoas["eva"]
    _, ana_id = pessoas["ana"]
    html = eva.get(f"/perfil?user_id={ana_id}").get_data(as_text=True)
    assert "Eva Martins" in html and "Ana Souza" not in html
    assert "Nada a receber" in html and "Nada a pagar" in html


def test_menu_tem_perfil(pessoas):
    ana, _ = pessoas["ana"]
    assert 'href="/perfil"' in ana.get("/painel").get_data(as_text=True)


# ---------- Editar item ----------

def test_editar_recalcula_cotas_e_mantem_pagador(churrasco, pessoas, db):
    racha_id, item_id, ana_id, bia_id, caio_id = churrasco
    ana, _ = pessoas["ana"]
    form = ana.get(f"/rachas/{racha_id}/itens/{item_id}/editar").get_data(as_text=True)
    assert 'value="100,00"' in form and "O pagador não pode ser alterado" in form
    resp = ana.post(
        f"/rachas/{racha_id}/itens/{item_id}/editar",
        data={"name": "Carne e pão", "valor": "90", "participants": [str(ana_id), str(bia_id)],
              "payer_id": str(bia_id)},  # tentativa de trocar o pagador: ignorada
    )
    assert resp.status_code == 302
    item = db.session.get(Item, item_id)
    db.session.refresh(item)
    assert (item.name, item.total_cents, item.payer_user_id) == ("Carne e pão", 9000, ana_id)
    cotas = dict(db.session.execute(select(ItemShare.user_id, ItemShare.amount_cents)).all())
    assert cotas == {ana_id: 4500, bia_id: 4500}
    assert balance_service.balance_map(racha_id) == {ana_id: 4500, bia_id: -4500, caio_id: 0}
    # Caio entrou pelo item e continua membro mesmo fora da divisão.
    assert db.session.get(RachaMember, (racha_id, caio_id)) is not None


def test_editar_invalido_nao_altera(churrasco, pessoas, db):
    racha_id, item_id, ana_id, *_ = churrasco
    ana, _ = pessoas["ana"]
    resp = ana.post(f"/rachas/{racha_id}/itens/{item_id}/editar",
                    data={"name": "Carne", "valor": "abc", "participants": [str(ana_id)]})
    assert resp.status_code == 200
    assert db.session.get(Item, item_id).total_cents == 10_000
    assert _contar(db, ItemShare) == 3


@pytest.mark.parametrize("acao", ["editar", "excluir"])
def test_item_bloqueado_apos_acerto(churrasco, pessoas, db, acao):
    racha_id, item_id, _, bia_id, _ = churrasco
    ana, _ = pessoas["ana"]
    confirmar(ana, racha_id, bia_id)
    assert "bi-pencil" not in ana.get(f"/rachas/{racha_id}").get_data(as_text=True)
    resp = ana.post(f"/rachas/{racha_id}/itens/{item_id}/{acao}",
                    data={"name": "X", "valor": "1", "participants": [str(bia_id)]})
    assert resp.status_code == 302
    assert db.session.get(Item, item_id).total_cents == 10_000


@pytest.mark.parametrize("acao", ["editar", "excluir"])
def test_item_bloqueado_em_racha_fechado(churrasco, pessoas, db, acao):
    racha_id, item_id, ana_id, *_ = churrasco
    ana, _ = pessoas["ana"]
    ana.post(f"/rachas/{racha_id}/fechar")
    resp = ana.post(f"/rachas/{racha_id}/itens/{item_id}/{acao}",
                    data={"name": "X", "valor": "1", "participants": [str(ana_id)]})
    assert resp.status_code == 302
    assert _contar(db, Item) == 1 and db.session.get(Item, item_id).name == "Carne"


# ---------- Excluir item ----------

def test_excluir_item_com_confirmacao(churrasco, pessoas, db):
    racha_id, item_id, ana_id, bia_id, caio_id = churrasco
    ana, _ = pessoas["ana"]
    pagina = ana.get(f"/rachas/{racha_id}/itens/{item_id}/excluir").get_data(as_text=True)
    assert "Excluir “Carne”?" in pagina and "3 pessoas" in pagina
    assert _contar(db, Item) == 1  # abrir a confirmação não exclui
    resp = ana.post(f"/rachas/{racha_id}/itens/{item_id}/excluir")
    assert resp.status_code == 302
    assert _contar(db, Item) == 0 and _contar(db, ItemShare) == 0
    assert balance_service.balance_map(racha_id) == {ana_id: 0, bia_id: 0, caio_id: 0}


def test_excluir_um_item_nao_afeta_outro(churrasco, pessoas, db):
    racha_id, item_id, ana_id, bia_id, _ = churrasco
    ana, _ = pessoas["ana"]
    lancar_item(ana, racha_id, "Pão", "10", ana_id, [ana_id, bia_id])
    ana.post(f"/rachas/{racha_id}/itens/{item_id}/excluir")
    assert db.session.scalars(select(Item.name)).all() == ["Pão"]


# ---------- Fechar racha ----------

def test_dono_fecha_racha(churrasco, pessoas, db):
    racha_id, _, _, bia_id, _ = churrasco
    ana, _ = pessoas["ana"]
    assert "Fechar “Churrasco”?" in ana.get(f"/rachas/{racha_id}/fechar").get_data(as_text=True)
    assert db.session.get(Racha, racha_id).status == ABERTO
    ana.post(f"/rachas/{racha_id}/fechar")
    db.session.expire_all()
    assert db.session.get(Racha, racha_id).status == FECHADO
    html = ana.get(f"/rachas/{racha_id}").get_data(as_text=True)
    assert "Este racha está fechado" in html and "Fechar racha" not in html
    resp, _ = confirmar(ana, racha_id, bia_id)  # recebimentos continuam
    assert resp.status_code == 302 and _contar(db, Settlement) == 1


def test_fechar_de_novo_nao_da_erro(churrasco, pessoas):
    racha_id, *_ = churrasco
    ana, _ = pessoas["ana"]
    ana.post(f"/rachas/{racha_id}/fechar")
    assert ana.post(f"/rachas/{racha_id}/fechar").status_code == 302


# ---------- Excluir racha ----------

def test_excluir_racha_exige_caixa_marcada(churrasco, pessoas, db):
    racha_id, *_ = churrasco
    ana, _ = pessoas["ana"]
    pagina = ana.get(f"/rachas/{racha_id}/excluir").get_data(as_text=True)
    assert "Isso apagará tudo" in pagina and "1 item " in pagina and "3 pessoas" in pagina
    resp = ana.post(f"/rachas/{racha_id}/excluir", data={})
    assert resp.status_code == 200 and "Marque a caixa" in resp.get_data(as_text=True)
    assert _contar(db, Racha) == 1


def test_excluir_racha_apaga_tudo_e_atualiza_resumo(churrasco, pessoas, db):
    racha_id, _, _, bia_id, _ = churrasco
    ana, _ = pessoas["ana"]
    bia, _ = pessoas["bia"]
    confirmar(ana, racha_id, bia_id)
    resp = ana.post(f"/rachas/{racha_id}/excluir", data={"entendo": "y"})
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/rachas")
    for modelo in (Racha, RachaMember, Item, ItemShare, Settlement):
        assert _contar(db, modelo) == 0, modelo.__name__
    assert "Churrasco" not in bia.get("/rachas").get_data(as_text=True)
    assert "Nada a pagar" in bia.get("/perfil").get_data(as_text=True)
