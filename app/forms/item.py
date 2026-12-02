"""Formulário de item. As opções de pagador/participantes são definidas pela rota (IT02).

O WTForms já recusa valores fora das opções; o serviço confere de novo (SE02).
O formulário não tem campos de cota nem de total calculado: isso é feito no servidor.
"""

from wtforms import SelectField, SelectMultipleField, StringField
from wtforms.validators import DataRequired, Length
from wtforms.widgets import CheckboxInput, ListWidget

from .auth import _collapse, _strip
from .base import BaseForm


class ItemForm(BaseForm):
    name = StringField(
        "Nome do item",
        filters=[_collapse],
        validators=[DataRequired("Dê um nome ao item."), Length(1, 60, "Use até 60 caracteres.")],
    )
    valor = StringField(
        "Valor total (R$)",
        filters=[_strip],
        validators=[DataRequired("Informe o valor."), Length(max=12)],
    )
    payer_id = SelectField("Quem pagou", coerce=int, validate_choice=True)
    participants = SelectMultipleField(
        "Quem divide",
        coerce=int,
        widget=ListWidget(prefix_label=False),
        option_widget=CheckboxInput(),
        validators=[DataRequired("Marque ao menos uma pessoa.")],
    )


class ItemEditForm(BaseForm):
    """Edição: nome, valor e participantes. O pagador não muda (como no Android)."""

    name = ItemForm.name
    valor = ItemForm.valor
    participants = ItemForm.participants
