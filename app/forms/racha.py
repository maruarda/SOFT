"""Formulário de racha com limites da SE12."""

from wtforms import HiddenField, StringField
from wtforms.validators import DataRequired, Length, Optional

from .auth import _collapse
from .base import BaseForm


class RachaForm(BaseForm):
    name = StringField(
        "Nome do racha",
        filters=[_collapse],
        validators=[DataRequired("Dê um nome ao racha."), Length(1, 60, "Use até 60 caracteres.")],
    )
    place_name = StringField(
        "Local (opcional)",
        filters=[_collapse],
        validators=[Optional(), Length(max=120, message="Use até 120 caracteres.")],
    )
    # Preenchidos por static/js/geo.js só depois que a pessoa clica e o navegador permite (RA02).
    latitude = HiddenField(filters=[_collapse])
    longitude = HiddenField(filters=[_collapse])
