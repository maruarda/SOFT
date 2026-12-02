"""Comandos de linha de comando. `flask --app app seed-demo` cria dados FICTÍCIOS para a apresentação."""

import os

import click
from flask import Flask
from sqlalchemy import select

from .extensions import db
from .models import User
from .services import auth_service, friend_service, item_service, racha_service

# Pessoas fictícias (domínio reservado example.com). Nunca use dados reais aqui.
PESSOAS_DEMO = (
    ("Ana Souza", "ana@example.com", 3),
    ("Bia Lima", "bia@example.com", 8),
    ("Caio Rocha", "caio@example.com", 12),
    ("Eva Martins", "eva@example.com", 17),  # fica de fora do racha: serve para mostrar o 404
)


@click.command("seed-demo")
def seed_demo() -> None:
    """Cria Ana, Bia, Caio e Eva, amizades e o racha "Churrasco de sábado" com um item de R$ 100,00.

    A senha das contas vem da variável DEMO_PASSWORD (arquivo .env); ela não é exibida.
    """
    senha = os.environ.get("DEMO_PASSWORD", "")
    if len(senha) < 8:
        raise click.ClickException("Defina DEMO_PASSWORD no .env (mínimo de 8 caracteres) antes de rodar o seed.")

    emails = [email for _, email, _ in PESSOAS_DEMO]
    existentes = db.session.scalars(select(User.email).where(User.email.in_(emails))).all()
    if existentes:
        raise click.ClickException(
            "As contas de demonstração já existem. Para recomeçar, use um banco novo "
            "(apague instance/rachaapp.db e rode `flask --app app db upgrade`)."
        )

    usuarios = {}
    for nome, email, avatar in PESSOAS_DEMO:
        usuarios[email] = auth_service.register_user(nome, email, senha, avatar)
    db.session.flush()
    ana, bia, caio = (usuarios[e] for e in emails[:3])

    friend_service.create_accepted_friendship(ana.id, bia.id)
    friend_service.create_accepted_friendship(ana.id, caio.id)
    racha = racha_service.create_racha(ana, "Churrasco de sábado", "Casa da Bia")
    db.session.flush()
    item_service.create_item(racha, ana.id, "Carne", "100,00", ana.id, [ana.id, bia.id, caio.id])
    db.session.commit()

    click.echo("Dados de demonstração criados:")
    for nome, email, _ in PESSOAS_DEMO:
        click.echo(f"  - {nome} <{email}>")
    click.echo("Senha: a definida em DEMO_PASSWORD no .env.")
    click.echo("Racha: 'Churrasco de sábado' com 'Carne' R$ 100,00 pago por Ana e dividido por Ana, Bia e Caio.")


def register_commands(app: Flask) -> None:
    app.cli.add_command(seed_demo)
