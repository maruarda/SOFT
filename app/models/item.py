from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .user import User, utcnow


class Item(db.Model):
    """Despesa paga por uma pessoa dentro de um racha (IT01)."""

    __tablename__ = "item"
    __table_args__ = (CheckConstraint("total_cents > 0", name="total_positivo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    racha_id: Mapped[int] = mapped_column(ForeignKey("racha.id", ondelete="CASCADE"), index=True)
    payer_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    name: Mapped[str] = mapped_column(String(60))
    total_cents: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    payer: Mapped[User] = relationship(foreign_keys=[payer_user_id])
    shares: Mapped[list["ItemShare"]] = relationship(
        back_populates="item", cascade="all, delete-orphan", passive_deletes=True
    )


class ItemShare(db.Model):
    """Cota de um participante num item. A soma das cotas é o total do item."""

    __tablename__ = "item_share"
    __table_args__ = (CheckConstraint("amount_cents > 0", name="cota_positiva"),)

    item_id: Mapped[int] = mapped_column(ForeignKey("item.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), primary_key=True)
    amount_cents: Mapped[int]

    item: Mapped[Item] = relationship(back_populates="shares")
    user: Mapped[User] = relationship()
