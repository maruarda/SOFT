import pytest
from flask import g, has_app_context
from flask.testing import FlaskClient

from app import create_app
from app.extensions import db as _db

SENHA = "senha-de-teste-123"


class ClienteIsolado(FlaskClient):
    """Com o contexto de app aberto pela fixture, as requisições do teste compartilham o mesmo `g`,
    onde o Flask-Login guarda o usuário. No servidor real cada requisição tem o seu; aqui limpamos
    esse cache antes de cada requisição para que clientes diferentes não "herdem" o login."""

    def open(self, *args, **kwargs):
        if has_app_context():
            g.pop("_login_user", None)
        return super().open(*args, **kwargs)


@pytest.fixture()
def app(tmp_path):
    app = create_app(
        "testing",
        overrides={"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'teste.db'}"},
    )
    app.test_client_class = ClienteIsolado
    with app.app_context():
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db(app):
    return _db


def cadastrar(client, nome="Ana Souza", email="ana@example.com", senha=SENHA, avatar=1):
    return client.post(
        "/cadastro",
        data={
            "name": nome,
            "email": email,
            "password": senha,
            "confirm": senha,
            "avatar_id": str(avatar),
        },
    )


def entrar(client, email="ana@example.com", senha=SENHA, next_url=None):
    url = "/entrar" + (f"?next={next_url}" if next_url else "")
    return client.post(url, data={"email": email, "password": senha})


PESSOAS = {
    "ana": ("Ana Souza", "ana@example.com"),
    "bia": ("Bia Lima", "bia@example.com"),
    "caio": ("Caio Rocha", "caio@example.com"),
    "eva": ("Eva Martins", "eva@example.com"),  # sempre de fora dos rachas nos testes
}


@pytest.fixture()
def pessoas(app):
    """Cadastra Ana, Bia, Caio e Eva; devolve {apelido: (cliente logado, user_id)}."""
    from sqlalchemy import select

    from app.models import User

    resultado = {}
    for apelido, (nome, email) in PESSOAS.items():
        cliente = app.test_client()
        cadastrar(cliente, nome=nome, email=email)
        entrar(cliente, email=email)
        user_id = _db.session.scalars(select(User.id).where(User.email == email)).one()
        _db.session.rollback()  # libera a leitura para as requisições seguintes (SQLite)
        resultado[apelido] = (cliente, user_id)
    return resultado


def criar_racha(cliente, nome="Churrasco", local="Casa da Bia"):
    resp = cliente.post("/rachas/novo", data={"name": nome, "place_name": local})
    assert resp.status_code == 302, resp.get_data(as_text=True)
    return int(resp.headers["Location"].rstrip("/").split("/")[-1])


def tornar_amigos(cliente, *amigos_ids):
    from app.extensions import db
    from app.services import friend_service

    with cliente.session_transaction() as sessao:
        dono_id = int(sessao["_user_id"])
    for amigo_id in amigos_ids:
        friend_service.create_accepted_friendship(dono_id, amigo_id)
    db.session.commit()


def lancar_item(cliente, racha_id, nome="Carne", valor="100,00", pagador=None, participantes=(), **extra):
    dados = {"name": nome, "valor": valor, "participants": [str(p) for p in participantes], **extra}
    if pagador is not None:
        dados["payer_id"] = str(pagador)
    return cliente.post(f"/rachas/{racha_id}/itens/novo", data=dados)


def operacao_do_formulario(cliente, racha_id, devedor_id):
    """Abre a página do membro (como o navegador) e devolve o operation_id do formulário, se houver."""
    import re

    html = cliente.get(f"/rachas/{racha_id}/membros/{devedor_id}").get_data(as_text=True)
    achado = re.search(r'name="operation_id" type="hidden" value="([0-9a-f-]{36})"', html) or re.search(
        r'id="operation_id" name="operation_id" type="hidden" value="([0-9a-f-]{36})"', html
    )
    return achado.group(1) if achado else None


def confirmar(cliente, racha_id, devedor_id, operacao=None):
    if operacao is None:
        operacao = operacao_do_formulario(cliente, racha_id, devedor_id) or "00000000-0000-4000-8000-000000000000"
    resp = cliente.post(
        f"/rachas/{racha_id}/acertos", data={"debtor_user_id": str(devedor_id), "operation_id": operacao}
    )
    return resp, operacao


@pytest.fixture()
def ana(client):
    cadastrar(client)
    return "ana@example.com"


@pytest.fixture()
def ana_logada(client, ana):
    entrar(client)
    return client
