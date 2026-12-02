"""Configurações por ambiente. Segredos vêm de variáveis de ambiente (SE09)."""

import os
import secrets
from datetime import timedelta


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")  # padrão definido na factory
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Sessão (SE08)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_HTTPONLY = True
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    # CSRF (SE05): token vale enquanto a sessão for válida.
    WTF_CSRF_TIME_LIMIT = int(timedelta(hours=8).total_seconds())

    # Mensagens do WTForms pelas traduções embutidas (pt_BR), sem depender do Flask-Babel.
    WTF_I18N_ENABLED = False

    # Limita o tamanho de qualquer requisição (formulários pequenos).
    MAX_CONTENT_LENGTH = 1024 * 1024

    REQUIRE_SECRET_KEY = True


class DevelopmentConfig(BaseConfig):
    # Execução local em http://127.0.0.1; com HTTPS, voltar para True.
    SESSION_COOKIE_SECURE = False


class DemoConfig(DevelopmentConfig):
    """Demonstração local em sala (http). Mesmo comportamento do desenvolvimento, sem debug."""


class ProductionConfig(BaseConfig):
    """Servidor exposto na internet, atrás de proxy com HTTPS (nginx). Ver docs/implantacao.md."""

    SESSION_COOKIE_SECURE = True
    # Prefixo __Host-: o navegador só aceita o cookie via HTTPS, no caminho "/" e sem domínio compartilhado.
    SESSION_COOKIE_NAME = "__Host-rachaapp"
    PREFERRED_URL_SCHEME = "https"
    HSTS = True


class TestingConfig(BaseConfig):
    TESTING = True
    SESSION_COOKIE_SECURE = False
    WTF_CSRF_ENABLED = False  # habilitado explicitamente nos testes de CSRF
    REQUIRE_SECRET_KEY = False
    # Chave aleatória por execução: não é um segredo reutilizável.
    SECRET_KEY = secrets.token_hex(32)


CONFIGS = {
    "development": DevelopmentConfig,
    "demo": DemoConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
