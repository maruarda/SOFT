from datetime import UTC, datetime

from flask_login import UserMixin
from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column
from werkzeug.security import check_password_hash, generate_password_hash

from ..branding import AVATAR_COUNT
from ..extensions import db


def utcnow() -> datetime:
    return datetime.now(UTC)


class User(UserMixin, db.Model):
    __tablename__ = "user"
    __table_args__ = (CheckConstraint(f"avatar_id BETWEEN 1 AND {AVATAR_COUNT}", name="avatar_range"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    avatar_id: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    @property
    def first_name(self) -> str:
        return self.name.split(" ", 1)[0]

    def set_password(self, senha: str) -> None:
        # SE06: algoritmo padrão atual da Werkzeug, com sal.
        self.password_hash = generate_password_hash(senha)

    def check_password(self, senha: str) -> bool:
        return check_password_hash(self.password_hash, senha)

    def __repr__(self) -> str:  # sem e-mail (SE14)
        return f"<User {self.id}>"
