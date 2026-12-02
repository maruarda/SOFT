"""Testes unitários das classes de configuração e da Fábrica (create_app).

Críticos porque uma configuração errada em produção desliga proteções (cookie seguro, HSTS, CSRF).
"""

import pytest

from app import create_app
from app.config import CONFIGS, BaseConfig, DemoConfig, DevelopmentConfig, ProductionConfig, TestingConfig


def test_fabrica_conhece_todos_os_ambientes():
    assert CONFIGS == {
        "development": DevelopmentConfig,
        "demo": DemoConfig,
        "production": ProductionConfig,
        "testing": TestingConfig,
    }


def test_todas_as_configuracoes_herdam_da_base():
    for classe in CONFIGS.values():
        assert issubclass(classe, BaseConfig)


def test_producao_liga_protecoes():
    assert ProductionConfig.SESSION_COOKIE_SECURE is True
    assert ProductionConfig.HSTS is True
    assert ProductionConfig.SESSION_COOKIE_NAME.startswith("__Host-")
    assert ProductionConfig.REQUIRE_SECRET_KEY is True


def test_base_protege_cookies_e_limita_requisicao():
    assert BaseConfig.SESSION_COOKIE_HTTPONLY is True
    assert BaseConfig.SESSION_COOKIE_SAMESITE == "Lax"
    assert BaseConfig.MAX_CONTENT_LENGTH == 1024 * 1024


def test_testes_nao_exigem_segredo_fixo():
    assert TestingConfig.TESTING is True
    assert TestingConfig.REQUIRE_SECRET_KEY is False
    assert len(TestingConfig.SECRET_KEY) == 64


def test_fabrica_recusa_ambiente_desconhecido():
    with pytest.raises(RuntimeError, match="FLASK_CONFIG"):
        create_app("inexistente")


def test_fabrica_exige_secret_key_fora_dos_testes():
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production", overrides={"SECRET_KEY": None})


def test_fabrica_entrega_app_configurada(tmp_path):
    app = create_app("testing", overrides={"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 't.db'}"})
    assert app.config["TESTING"] is True
    assert "auth" in app.blueprints and "rachas" in app.blueprints
