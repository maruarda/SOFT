"""Fábrica da aplicação RachaApp Web."""

import os

from dotenv import load_dotenv
from flask import Flask, render_template
from flask_wtf.csrf import CSRFError
from werkzeug.middleware.proxy_fix import ProxyFix

from . import branding, ui_config
from .config import CONFIGS
from .extensions import csrf, db, login_manager, migrate
from .services.money import format_brl

SECURITY_HEADERS = {
    # SE11: nada de CDN, script inline ou estilo inline.
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "geolocation=(self), camera=(), microphone=()",
}


def create_app(config_name: str | None = None, overrides: dict | None = None) -> Flask:
    load_dotenv()
    config_name = config_name or os.environ.get("FLASK_CONFIG", "development")
    if config_name not in CONFIGS:
        raise RuntimeError(f"FLASK_CONFIG inválido: {config_name!r}")

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(CONFIGS[config_name])
    # Relê o ambiente após load_dotenv (a classe foi avaliada na importação).
    if not app.config.get("TESTING"):
        app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or None
        app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")
    if overrides:
        app.config.update(overrides)

    # Atrás do nginx: usa o IP real do visitante e o esquema https (limite de login e cookies seguros).
    # Só ligue com TRUST_PROXY=1 quando houver de fato um proxy confiável na frente (senão o IP pode ser forjado).
    if os.environ.get("TRUST_PROXY") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    if app.config.get("REQUIRE_SECRET_KEY") and not app.config.get("SECRET_KEY"):
        raise RuntimeError(
            "SECRET_KEY não definida. Copie .env.example para .env e gere uma chave "
            "(veja as instruções no próprio arquivo)."
        )

    os.makedirs(app.instance_path, exist_ok=True)
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        caminho = os.path.join(app.instance_path, "rachaapp.db")
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{caminho}"

    db.init_app(app)
    migrate.init_app(app, db, render_as_batch=True)
    csrf.init_app(app)
    login_manager.init_app(app)

    from . import (
        models,  # noqa: F401  (registra os modelos para as migrações)
        security_log,
    )
    from .routes import register_blueprints

    security_log.configure(app)
    register_blueprints(app)
    from .cli import register_commands

    register_commands(app)
    _register_template_helpers(app)
    _register_error_handlers(app)
    _register_security_headers(app)
    return app


def _register_template_helpers(app: Flask) -> None:
    app.jinja_env.filters["brl"] = format_brl
    app.context_processor(branding.template_context)
    app.context_processor(ui_config.template_context)
    app.jinja_env.filters["brl_signed"] = lambda c: format_brl(c, signed=True)


def _register_error_handlers(app: Flask) -> None:
    mensagens = {
        400: ("Requisição inválida", "Não foi possível processar o envio. Recarregue a página e tente de novo."),
        403: ("Acesso negado", "Você não tem permissão para esta ação."),
        404: ("Página não encontrada", "O endereço não existe ou você não tem acesso a ele."),
        405: ("Ação não permitida", "Esta ação não pode ser feita por este caminho."),
        413: ("Envio muito grande", "Os dados enviados excedem o limite permitido."),
        500: ("Algo deu errado", "Ocorreu um erro inesperado. Nenhuma alteração parcial foi salva."),
    }

    def render(code: int):
        titulo, texto = mensagens[code]
        return render_template("errors/erro.html", codigo=code, titulo=titulo, texto=texto), code

    for code in (400, 403, 404, 405, 413):
        app.register_error_handler(code, lambda _e, c=code: render(c))

    @app.errorhandler(CSRFError)
    def _csrf_error(_e):
        titulo = "Sessão expirada"
        texto = "O formulário expirou ou não pôde ser validado. Recarregue a página e envie novamente."
        return render_template("errors/erro.html", codigo=400, titulo=titulo, texto=texto), 400

    @app.errorhandler(500)
    def _internal_error(_e):
        db.session.rollback()  # SE10/SE15: nada parcial fica pendente
        return render(500)


def _register_security_headers(app: Flask) -> None:
    @app.after_request
    def _headers(response):
        for nome, valor in SECURITY_HEADERS.items():
            response.headers.setdefault(nome, valor)
        if app.config.get("HSTS"):
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response
