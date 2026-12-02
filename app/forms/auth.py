"""Formulários de identidade com campos explícitos e limites da SE12."""

import re

from wtforms import EmailField, PasswordField, RadioField, StringField
from wtforms.validators import DataRequired, Email, EqualTo, Length

from ..models import AVATAR_COUNT
from .base import BaseForm


def _strip(valor):
    return valor.strip() if isinstance(valor, str) else valor


def _collapse(valor):
    return re.sub(r"\s+", " ", valor).strip() if isinstance(valor, str) else valor


class CadastroForm(BaseForm):
    name = StringField(
        "Nome completo",
        filters=[_collapse],
        validators=[DataRequired("Informe seu nome."), Length(2, 80, "Use de 2 a 80 caracteres.")],
    )
    email = EmailField(
        "E-mail",
        filters=[_strip],
        validators=[
            DataRequired("Informe seu e-mail."),
            Email("Informe um e-mail válido."),
            Length(max=254, message="E-mail muito longo."),
        ],
    )
    password = PasswordField(
        "Senha",
        validators=[DataRequired("Crie uma senha."), Length(8, 128, "Use de 8 a 128 caracteres.")],
    )
    confirm = PasswordField(
        "Confirme a senha",
        validators=[DataRequired("Repita a senha."), EqualTo("password", "As senhas não coincidem.")],
    )
    avatar_id = RadioField(
        "Escolha seu avatar",
        choices=[(i, f"Avatar {i}") for i in range(1, AVATAR_COUNT + 1)],
        coerce=int,
        default=1,
        validators=[DataRequired("Escolha um avatar.")],
    )


class EntrarForm(BaseForm):
    email = EmailField(
        "E-mail",
        filters=[_strip],
        validators=[DataRequired("Informe seu e-mail."), Length(max=254)],
    )
    password = PasswordField("Senha", validators=[DataRequired("Informe sua senha."), Length(max=128)])


class PerfilForm(BaseForm):
    name = StringField(
        "Nome completo",
        filters=[_collapse],
        validators=[DataRequired("Informe seu nome."), Length(2, 80, "Use de 2 a 80 caracteres.")],
    )
    avatar_id = RadioField(
        "Escolha seu avatar",
        choices=[(i, f"Avatar {i}") for i in range(1, AVATAR_COUNT + 1)],
        coerce=int,
        validators=[DataRequired("Escolha um avatar.")],
    )
