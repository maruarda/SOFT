"""Log de eventos de segurança (SE14).

Grava em instance/logs/security.log (fora do Git). Nunca registra senha, hash, token CSRF
nem e-mail completo: e-mails passam por mask_email.
"""

import logging
import os
from logging.handlers import RotatingFileHandler

from flask import Flask, has_request_context, request
from flask_login import current_user

LOGGER_NAME = "rachaapp.security"
logger = logging.getLogger(LOGGER_NAME)


def configure(app: Flask) -> None:
    logger.setLevel(logging.INFO)
    if app.config.get("TESTING") or any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
        return  # nos testes os eventos são lidos pelo caplog, sem arquivo
    pasta = os.path.join(app.instance_path, "logs")
    os.makedirs(pasta, exist_ok=True)
    handler = RotatingFileHandler(os.path.join(pasta, "security.log"), maxBytes=1_000_000, backupCount=5,
                                  encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)


def event(nome: str, **campos) -> None:
    """Registra um evento como `evento=<nome> user_id=.. ip=.. rota=.. chave=valor`."""
    dados = {"evento": nome}
    if has_request_context():
        usuario = getattr(current_user, "id", None) if current_user and current_user.is_authenticated else None
        dados.update({"user_id": usuario, "ip": request.remote_addr, "rota": request.path})
    dados.update(campos)
    logger.info(" ".join(f"{chave}={valor}" for chave, valor in dados.items()))
