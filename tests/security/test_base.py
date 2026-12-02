"""Controles de base: SE04, SE05, SE06, SE08, SE09, SE10, SE11, SE15."""

import re
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app import create_app
from app.models import User
from tests.conftest import SENHA, cadastrar, entrar

pytestmark = pytest.mark.security

APP_DIR = Path(__file__).resolve().parents[2] / "app"


def test_se06_senha_guardada_apenas_como_hash(client, db):
    cadastrar(client)
    user = db.session.scalars(select(User)).one()
    assert SENHA not in user.password_hash
    assert user.password_hash.startswith(("scrypt:", "pbkdf2:"))
    assert user.check_password(SENHA)


def test_se06_senha_com_espacos_e_unicode(client):
    senha = "minha senha é ótima"
    cadastrar(client, senha=senha)
    assert entrar(client, senha=senha).headers["Location"].endswith("/painel")


def test_se05_csrf_obrigatorio_em_post(tmp_path):
    app = create_app(
        "testing",
        overrides={"WTF_CSRF_ENABLED": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'csrf.db'}"},
    )
    with app.app_context():
        from app.extensions import db

        db.create_all()
        client = app.test_client()
        for rota in ("/entrar", "/cadastro", "/sair"):
            resp = client.post(rota, data={"email": "a@example.com", "password": "x"})
            assert resp.status_code == 400, rota
        db.drop_all()


def test_se11_cabecalhos_de_seguranca(client):
    resp = client.get("/")
    csp = resp.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp and "frame-ancestors 'none'" in csp
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["Referrer-Policy"] == "same-origin"
    assert "Permissions-Policy" in resp.headers


def test_se11_templates_sem_script_inline_nem_cdn():
    for arquivo in (APP_DIR / "templates").rglob("*.html"):
        conteudo = arquivo.read_text(encoding="utf-8")
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", conteudo), arquivo
        assert not re.search(r"\son[a-z]+\s*=", conteudo), arquivo
        assert " style=" not in conteudo, arquivo
        assert "https://" not in conteudo, arquivo


def test_se04_se03_padroes_proibidos_no_codigo():
    # text( solto = sqlalchemy.text (SQL cru); métodos como ax.text( do Matplotlib não contam.
    proibidos = [r"\|\s*safe", r"Markup\(", r"(?<![\w.])text\(", r"sqlalchemy\.text", r"innerHTML",
                 r"debug\s*=\s*True", r"\.query\."]
    for arquivo in list(APP_DIR.rglob("*.py")) + list(APP_DIR.rglob("*.html")) + list(APP_DIR.rglob("*.js")):
        if "vendor" in arquivo.parts:
            continue
        conteudo = arquivo.read_text(encoding="utf-8")
        for padrao in proibidos:
            assert not re.search(padrao, conteudo), f"{padrao} em {arquivo}"


def test_se04_nome_com_html_e_escapado(client):
    cadastrar(client, nome='<script>alert(1)</script>"><img src=x>')
    entrar(client)
    html = client.get("/painel").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_se08_flags_do_cookie_de_sessao(client, ana):
    resp = entrar(client)
    cookie = resp.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_se08_cookie_secure_fora_do_desenvolvimento():
    from app.config import BaseConfig, DevelopmentConfig

    assert BaseConfig.SESSION_COOKIE_SECURE is True
    assert DevelopmentConfig.SESSION_COOKIE_SECURE is False


def test_se09_sem_secret_key_nao_inicia(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "")
    monkeypatch.setattr("app.load_dotenv", lambda: None)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("development")


def test_se09_gitignore_protege_segredos_e_banco():
    gitignore = (APP_DIR.parent / ".gitignore").read_text(encoding="utf-8")
    for padrao in (".env", "*.db", "instance/", ".venv/"):
        assert padrao in gitignore


def test_se10_erro_interno_generico(app, client):
    @app.route("/explodir")
    def explodir():
        raise RuntimeError("detalhe interno secreto")

    app.config["PROPAGATE_EXCEPTIONS"] = False
    resp = client.get("/explodir")
    assert resp.status_code == 500
    corpo = resp.get_data(as_text=True)
    assert "detalhe interno secreto" not in corpo and "Traceback" not in corpo


def test_se15_sqlite_com_chaves_estrangeiras(db):
    assert db.session.execute(text("PRAGMA foreign_keys")).scalar() == 1
