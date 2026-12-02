"""Identidade: ID01–ID05."""

from sqlalchemy import select

from app.branding import AVATAR_COUNT
from app.models import User
from tests.conftest import SENHA, cadastrar, entrar


def _usuarios(db):
    return db.session.scalars(select(User)).all()


def test_cadastro_valido(client, db):
    resp = cadastrar(client, avatar=7)
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/entrar")
    (user,) = _usuarios(db)
    assert user.name == "Ana Souza"
    assert not hasattr(user, "phone")
    assert user.avatar_id == 7


def test_cadastro_normaliza_email_e_nome(client, db):
    cadastrar(client, nome="  Ana   Souza ", email="  Ana@Example.COM ")
    (user,) = _usuarios(db)
    assert user.email == "ana@example.com"
    assert user.name == "Ana Souza"


def test_cadastro_prefill_email_no_login(client):
    cadastrar(client)
    html = client.get("/entrar").get_data(as_text=True)
    assert 'value="ana@example.com"' in html


def test_email_duplicado_mesmo_com_maiusculas(client, db):
    cadastrar(client)
    resp = cadastrar(client, nome="Outra Pessoa", email="ANA@example.com ")
    assert resp.status_code == 200
    assert "Não foi possível criar a conta" in resp.get_data(as_text=True)
    assert len(_usuarios(db)) == 1


def test_campos_invalidos_nao_gravam(client, db):
    casos = [
        {"nome": "A"},
        {"email": "sem-arroba"},
        {"senha": "curta"},
        {"senha": "x" * 129},
        {"avatar": AVATAR_COUNT + 1},
        {"avatar": 0},
    ]
    for caso in casos:
        resp = cadastrar(client, **caso)
        assert resp.status_code == 200, caso
    assert _usuarios(db) == []


def test_senhas_diferentes(client, db):
    client.post(
        "/cadastro",
        data={"name": "Ana", "email": "ana@example.com", "password": SENHA, "confirm": SENHA + "x", "avatar_id": "1"},
    )
    assert _usuarios(db) == []


def test_login_valido_abre_painel(client, ana):
    resp = entrar(client)
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/painel")
    html = client.get("/painel").get_data(as_text=True)
    assert "Olá, Ana." in html


def test_login_invalido_mensagem_generica(client, ana):
    senha_errada = entrar(client, senha="errada-123456").get_data(as_text=True)
    email_inexistente = entrar(client, email="ninguem@example.com").get_data(as_text=True)
    assert "E-mail ou senha inválidos." in senha_errada
    assert "E-mail ou senha inválidos." in email_inexistente
    assert client.get("/painel").status_code == 302


def test_anonimo_vai_para_login(client):
    resp = client.get("/painel")
    assert resp.status_code == 302
    assert "/entrar?next=" in resp.headers["Location"]


def test_next_interno_e_respeitado(client, ana):
    resp = entrar(client, next_url="/painel")
    assert resp.headers["Location"].endswith("/painel")


def test_next_externo_e_ignorado(client, ana):
    for destino in ("https://evil.example", "//evil.example", "/\\evil.example"):
        client.post("/sair")
        resp = entrar(client, next_url=destino)
        assert resp.headers["Location"].endswith("/painel"), destino


def test_logout_encerra_sessao(ana_logada):
    resp = ana_logada.post("/sair")
    assert resp.status_code == 302
    assert ana_logada.get("/painel").status_code == 302


def test_logout_por_get_nao_permitido(ana_logada):
    assert ana_logada.get("/sair").status_code == 405
    assert ana_logada.get("/painel").status_code == 200


def test_autenticado_nao_ve_cadastro_e_login(ana_logada):
    assert ana_logada.get("/cadastro").status_code == 302
    assert ana_logada.get("/entrar").status_code == 302
    assert ana_logada.get("/").status_code == 302


def test_painel_nao_mostra_email(client):
    cadastrar(client)
    entrar(client)
    html = client.get("/painel").get_data(as_text=True)
    assert "ana@example.com" not in html


def test_dono_pode_editar_nome_e_avatar(ana_logada, db):
    from app.models import User

    resp = ana_logada.post("/perfil", data={"name": "  Ana   Clara  ", "avatar_id": "12"})

    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/perfil")
    user = db.session.execute(select(User).where(User.email == "ana@example.com")).scalar_one()
    assert user.name == "Ana Clara"
    assert user.avatar_id == 12


def test_edicao_rejeita_nome_invalido_e_avatar_fora_da_lista(ana_logada, db):
    from app.models import User

    user = db.session.execute(select(User).where(User.email == "ana@example.com")).scalar_one()
    original_name = user.name
    original_avatar = user.avatar_id

    resp = ana_logada.post("/perfil", data={"name": "A", "avatar_id": "26"})

    assert resp.status_code == 200
    db.session.refresh(user)
    assert user.name == original_name
    assert user.avatar_id == original_avatar
