from wtforms import IntegerField
from wtforms.validators import DataRequired, NumberRange

from .base import BaseForm


class AdicionarAmigoForm(BaseForm):
    friend_id = IntegerField(validators=[DataRequired(), NumberRange(min=1)])
