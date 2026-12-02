"""Formulários de confirmação de ações (só CSRF ou caixa de ciência)."""

from wtforms import BooleanField
from wtforms.validators import DataRequired

from .base import BaseForm


class ConfirmacaoForm(BaseForm):
    """Ação simples confirmada por botão (fechar racha, excluir item)."""


class ExcluirRachaForm(BaseForm):
    entendo = BooleanField(
        "Entendo que isso apaga tudo: itens, cotas, saldos e recebimentos deste racha.",
        validators=[DataRequired("Marque a caixa para confirmar a exclusão.")],
    )
