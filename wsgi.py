"""Ponto de entrada do servidor de produção (Gunicorn): `gunicorn wsgi:app`.

A configuração vem do .env (FLASK_CONFIG=production, SECRET_KEY, TRUST_PROXY=1). Ver docs/implantacao.md.
"""

from app import create_app

app = create_app()
