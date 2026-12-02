"""Confirmação de recebimento: só identifica o devedor e a operação. O valor é calculado no servidor."""

from wtforms import HiddenField, IntegerField
from wtforms.validators import DataRequired, Length, NumberRange

from .base import BaseForm


class ConfirmarRecebimentoForm(BaseForm):
    debtor_user_id = IntegerField(validators=[DataRequired(), NumberRange(min=1)])
    operation_id = HiddenField(validators=[DataRequired(), Length(min=36, max=36)])
