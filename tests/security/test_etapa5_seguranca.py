"""Etapa 5: SE01 (dono/membro), SE07 (limite de login), SE14 (logs sem dados sensíveis)."""

import logging
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.models import Item, LoginAttempt, Racha
from app.security_log import LOGGER_NAME
from app.services import auth_service
from tests.conftest import SENHA, cadastrar, criar_racha, entrar, lancar_item, tornar_amigos

pytestmark = pytest.mark.security


@pytest.fixture()
def racha_com_bia(pessoas, db):
    ana, ana_id = pessoas["ana"]
    _, bia_id = pessoas["bia"]
    tornar_amigos(ana, bia_id)
    racha_id = criar_racha(ana)
    lancar_item(ana, racha_id, "Carne", "20", ana_id, [ana_id, bia_id])
    item_id = db.session.scalars(select(Item.id)).one()
    db.session.rollback()
    return racha_id, item_id


# ---------- SE01 ----------

def test_se01_membro_que_nao_e_dono_nao_fecha_nem_exclui(racha_com_bia, pessoas, db):
    racha_id, _ = racha_com_bia
    bia, _ = pessoas["bia"]
    html = bia.get(f"/rachas/{racha_id}").get_data(as_text=True)
    assert "Fechar racha" not in html and "Excluir racha" not in html
    for url in (f"/rachas/{racha_id}/fechar", f"/rachas/{racha_id}/excluir"):
        assert bia.get(url).status_code == 404
        assert bia.post(url, data={"entendo": "y"}).status_code == 404
    db.session.expire_all()
    assert db.session.get(Racha, racha_id).status == "ABERTO"


def test_se01_de_fora_nao_edita_nem_exclui_item(racha_com_bia, pessoas, db):
    racha_id, item_id = racha_com_bia
    eva, eva_id = pessoas["eva"]
    for acao in ("editar", "excluir"):
        assert eva.get(f"/rachas/{racha_id}/itens/{item_id}/{acao}").status_code == 404
        assert eva.post(f"/rachas/{racha_id}/itens/{item_id}/{acao}",
                        data={"name": "X", "valor": "1", "participants": [str(eva_id)]}).status_code == 404
    assert db.session.get(Item, item_id).name == "Carne"


def test_se01_item_de_outro_racha_pela_url(racha_com_bia, pessoas):
    _, item_id = racha_com_bia
    eva, _ = pessoas["eva"]
    racha_da_eva = criar_racha(eva, "Da Eva")
    assert eva.get(f"/rachas/{racha_da_eva}/itens/{item_id}/editar").status_code == 404
    assert eva.post(f"/rachas/{racha_da_eva}/itens/{item_id}/excluir").status_code == 404


def test_se01_perfil_exige_login(client):
    assert client.get("/perfil").status_code == 302


# ---------- SE07 ----------

def _falhar(cliente, vezes, ip="10.0.0.1"):
    for _ in range(vezes):
        cliente.post("/entrar", data={"email": "ana@example.com", "password": "errada-123"},
                     environ_base={"REMOTE_ADDR": ip})


def test_se07_bloqueia_apos_cinco_falhas(client, db):
    cadastrar(client)
    _falhar(client, 5)
    resp = client.post("/entrar", data={"email": "ana@example.com", "password": SENHA},
                       environ_base={"REMOTE_ADDR": "10.0.0.1"})
    assert resp.status_code == 200 and "E-mail ou senha inválidos." in resp.get_data(as_text=True)
    assert client.get("/painel").status_code == 302


def test_se07_outro_ip_nao_e_afetado(client):
    cadastrar(client)
    _falhar(client, 5, ip="10.0.0.1")
    resp = client.post("/entrar", data={"email": "ana@example.com", "password": SENHA},
                       environ_base={"REMOTE_ADDR": "10.0.0.2"})
    assert resp.status_code == 302


def test_se07_libera_depois_da_janela(client, monkeypatch):
    cadastrar(client)
    _falhar(client, 5)
    futuro = auth_service._agora() + timedelta(minutes=16)
    monkeypatch.setattr(auth_service, "_agora", lambda: futuro)
    resp = client.post("/entrar", data={"email": "ana@example.com", "password": SENHA},
                       environ_base={"REMOTE_ADDR": "10.0.0.1"})
    assert resp.status_code == 302


def test_se07_sucesso_zera_falhas_e_nao_guarda_email(client, db):
    cadastrar(client)
    _falhar(client, 3)
    assert db.session.scalar(select(func.count()).select_from(LoginAttempt)) == 3
    for tentativa in db.session.scalars(select(LoginAttempt)):
        assert "ana" not in tentativa.key_hash and len(tentativa.key_hash) == 64
    client.post("/entrar", data={"email": "ana@example.com", "password": SENHA},
                environ_base={"REMOTE_ADDR": "10.0.0.1"})
    assert db.session.scalar(select(func.count()).select_from(LoginAttempt)) == 0


# ---------- SE14 ----------

def test_se14_login_falho_registrado_sem_dados_sensiveis(client, caplog):
    cadastrar(client)
    with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
        entrar(client, senha="senha-errada-secreta")
    texto = "\n".join(r.getMessage() for r in caplog.records if r.name == LOGGER_NAME)
    assert "evento=login_falha" in texto
    assert "an***@example.com" in texto
    assert "ana@example.com" not in texto and "senha-errada-secreta" not in texto


def test_se14_acesso_negado_e_exclusao_registrados(racha_com_bia, pessoas, caplog):
    racha_id, _ = racha_com_bia
    ana, _ = pessoas["ana"]
    eva, _ = pessoas["eva"]
    with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
        eva.get(f"/rachas/{racha_id}")
        ana.post(f"/rachas/{racha_id}/excluir", data={"entendo": "y"})
    texto = "\n".join(r.getMessage() for r in caplog.records if r.name == LOGGER_NAME)
    assert "evento=acesso_negado_racha" in texto and f"racha_id={racha_id}" in texto
    assert "evento=racha_excluido" in texto


def test_rateio_js_servido_e_ligado_ao_formulario(racha_com_bia, pessoas):
    racha_id, _ = racha_com_bia
    ana, _ = pessoas["ana"]
    html = ana.get(f"/rachas/{racha_id}/itens/novo").get_data(as_text=True)
    assert "/static/js/rateio.js" in html and 'data-nome="Bia Lima"' in html
    js = ana.get("/static/js/rateio.js").get_data(as_text=True)
    assert "textContent" in js
