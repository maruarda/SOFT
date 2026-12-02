from flask_wtf import FlaskForm


class BaseForm(FlaskForm):
    """Formulário base: mensagens padrão do WTForms em português (ex.: "Escolha inválida")."""

    class Meta:
        locales = ("pt_BR", "pt")
