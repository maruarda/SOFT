from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .user import utcnow


class LoginAttempt(db.Model):
    """Falha de login recente, para o limite de tentativas (SE07).

    Guarda só um HMAC de e-mail+IP com a SECRET_KEY (minimização de dados): não dá para saber quem tentou.
    """

    __tablename__ = "login_attempt"

    id: Mapped[int] = mapped_column(primary_key=True)
    key_hash: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
