"""Fluxo completo da SPEC.md (4.10) e comando seed-demo (4.9)."""

from sqlalchemy import select

from app import create_app
from app.extensions import db as _db
from app.models import Settlement, User
from app.services import balance_service
from tests.conftest import PESSOAS, cadastrar, confirmar, criar_racha, entrar, lancar_item, tornar_amigos


def test_fluxo_ana_bia_caio_com_reinicio(app, tmp_path):
    clientes = {}
    for apelido in ("ana", "bia", "caio"):
        nome, email = PESSOAS[apelido]
        cliente = app.test_client()
        assert cadastrar(cliente, nome=nome, email=email).status_code == 302
        assert entrar(cliente, email=email).status_code == 302
        clientes[apelido] = cliente
    ids = {a: _db.session.scalars(select(User.id).where(User.email == PESSOAS[a][1])).one() for a in clientes}
    _db.session.rollback()
    ana = clientes["ana"]

    tornar_amigos(ana, ids["bia"], ids["caio"])
    racha_id = criar_racha(ana, "Churrasco de sábado", "Casa da Bia")
    lancar_item(ana, racha_id, "Carne", "100,00", ids["ana"], list(ids.values()))

    saldos = ana.get(f"/rachas/{racha_id}?aba=saldos").get_data(as_text=True)
    assert "+R$ 66,66" in saldos and saldos.count("−R$ 33,33") == 2

    resp, _ = confirmar(ana, racha_id, ids["bia"])
    assert resp.status_code == 302
    assert "R$ 33,33" in ana.get("/painel").get_data(as_text=True)
    assert "R$ 0,00" in clientes["bia"].get("/painel").get_data(as_text=True)

    # "Reiniciar o servidor": nova aplicação lendo o mesmo arquivo de banco.
    uri = app.config["SQLALCHEMY_DATABASE_URI"]
    _db.session.remove()
    outro_app = create_app("testing", overrides={"SQLALCHEMY_DATABASE_URI": uri})
    with outro_app.app_context():
        assert balance_service.balance_map(racha_id) == {ids["ana"]: 3333, ids["bia"]: 0, ids["caio"]: -3333}
        assert len(_db.session.scalars(select(Settlement)).all()) == 1


def test_seed_demo(app, monkeypatch):
    runner = app.test_cli_runner()
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    resultado = runner.invoke(args=["seed-demo"])
    assert resultado.exit_code != 0 and "DEMO_PASSWORD" in resultado.output

    monkeypatch.setenv("DEMO_PASSWORD", "senha-da-demo-123")
    resultado = runner.invoke(args=["seed-demo"])
    assert resultado.exit_code == 0, resultado.output
    assert "senha-da-demo-123" not in resultado.output
    assert len(_db.session.scalars(select(User)).all()) == 4

    repetido = runner.invoke(args=["seed-demo"])
    assert repetido.exit_code != 0 and "já existem" in repetido.output

    cliente = app.test_client()
    entrar(cliente, email="ana@example.com", senha="senha-da-demo-123")
    html = cliente.get("/painel").get_data(as_text=True)
    assert "Churrasco de sábado" in html and "R$ 66,66" in html
