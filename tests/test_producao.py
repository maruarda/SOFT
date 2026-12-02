"""Configuração de produção (VM na internet): docs/implantacao.md."""

import pytest
from werkzeug.middleware.proxy_fix import ProxyFix

from app import create_app

pytestmark = pytest.mark.security


@pytest.fixture()
def app_producao(tmp_path, monkeypatch):
    monkeypatch.setattr("app.load_dotenv", lambda: None)
    monkeypatch.setenv("SECRET_KEY", "chave-de-teste-" + "x" * 40)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'prod.db'}")
    monkeypatch.setenv("TRUST_PROXY", "1")
    return create_app("production")


def test_producao_cookie_seguro_e_hsts(app_producao):
    assert app_producao.config["SESSION_COOKIE_SECURE"] is True
    assert app_producao.config["SESSION_COOKIE_NAME"].startswith("__Host-")
    assert app_producao.config["DEBUG"] is False
    resp = app_producao.test_client().get("/", base_url="https://exemplo.test")
    assert "max-age=31536000" in resp.headers["Strict-Transport-Security"]


def test_producao_confia_no_proxy_so_com_trust_proxy(app_producao, monkeypatch):
    assert isinstance(app_producao.wsgi_app, ProxyFix)
    monkeypatch.setenv("TRUST_PROXY", "0")
    assert not isinstance(create_app("production").wsgi_app, ProxyFix)


def test_producao_exige_secret_key(monkeypatch):
    monkeypatch.setattr("app.load_dotenv", lambda: None)
    monkeypatch.setenv("SECRET_KEY", "")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production")


def test_desenvolvimento_sem_hsts(client):
    assert "Strict-Transport-Security" not in client.get("/").headers


def test_wsgi_importa_app(monkeypatch, tmp_path):
    import importlib

    monkeypatch.setattr("app.load_dotenv", lambda: None)
    monkeypatch.setenv("SECRET_KEY", "y" * 64)
    monkeypatch.setenv("FLASK_CONFIG", "production")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'w.db'}")
    wsgi = importlib.import_module("wsgi")
    assert wsgi.app.config["SESSION_COOKIE_SECURE"] is True


def test_producao_login_por_https_atras_do_proxy(app_producao):
    """Simula o nginx: HTTP interno com X-Forwarded-Proto=https; o cookie __Host- precisa funcionar."""
    from app.extensions import db
    from app.services import auth_service

    app_producao.config["WTF_CSRF_ENABLED"] = False
    with app_producao.app_context():
        db.create_all()
        auth_service.register_user("Ana Souza", "ana@example.com", "senha-forte-123", 1)
        db.session.commit()
    cliente = app_producao.test_client()
    proxy = {"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.7", "X-Forwarded-Host": "rachaapp.test"}
    resp = cliente.post("/entrar", data={"email": "ana@example.com", "password": "senha-forte-123"}, headers=proxy)
    cookie = resp.headers.get("Set-Cookie", "")
    assert resp.status_code == 302
    assert cookie.startswith("__Host-rachaapp=") and "Secure" in cookie and "Path=/" in cookie
    assert "Domain=" not in cookie
    assert cliente.get("/painel", headers=proxy).status_code == 200


def test_producao_limite_de_login_usa_ip_real(app_producao):
    """Com TRUST_PROXY=1, 5 falhas de um IP não bloqueiam outro IP (todos chegam do nginx como 127.0.0.1)."""
    from app.extensions import db
    from app.services import auth_service

    app_producao.config["WTF_CSRF_ENABLED"] = False
    with app_producao.app_context():
        db.create_all()
        auth_service.register_user("Ana Souza", "ana@example.com", "senha-forte-123", 1)
        db.session.commit()
    cliente = app_producao.test_client()

    def tentar(ip, senha):
        cabecalhos = {"X-Forwarded-Proto": "https", "X-Forwarded-For": ip}
        return cliente.post("/entrar", data={"email": "ana@example.com", "password": senha}, headers=cabecalhos)

    for _ in range(5):
        tentar("198.51.100.1", "errada-123")
    assert tentar("198.51.100.1", "senha-forte-123").status_code == 200   # bloqueado
    assert tentar("198.51.100.2", "senha-forte-123").status_code == 302   # outro IP entra
