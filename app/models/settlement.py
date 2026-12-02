from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .user import User, utcnow


class Settlement(db.Model):
    """Recebimento confirmado pelo credor: um pagamento feito FORA do site (FI03).

    `operation_id` é único: reenviar o mesmo formulário não desconta duas vezes (FI04, SE15).
    """

    __tablename__ = "settlement"
    __table_args__ = (
        CheckConstraint("amount_cents > 0", name="valor_positivo"),
        CheckConstraint("debtor_user_id <> creditor_user_id", name="pessoas_distintas"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    racha_id: Mapped[int] = mapped_column(ForeignKey("racha.id", ondelete="CASCADE"), index=True)
    debtor_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    creditor_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    amount_cents: Mapped[int]
    confirmed_by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    operation_id: Mapped[str] = mapped_column(String(36), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    debtor: Mapped[User] = relationship(foreign_keys=[debtor_user_id])
    creditor: Mapped[User] = relationship(foreign_keys=[creditor_user_id])
