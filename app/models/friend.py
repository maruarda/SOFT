from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .user import User, utcnow


class Friendship(db.Model):
    """Relação canônica entre um par de usuários, pendente ou aceita."""

    __tablename__ = "friendship"
    __table_args__ = (
        CheckConstraint("user_low_id < user_high_id", name="ordered_users"),
        CheckConstraint("status IN ('pending', 'accepted')", name="valid_status"),
        CheckConstraint(
            "requested_by_user_id IS NULL OR requested_by_user_id IN (user_low_id, user_high_id)",
            name="requester_is_participant",
        ),
        CheckConstraint(
            "status = 'accepted' OR requested_by_user_id IS NOT NULL",
            name="pending_has_requester",
        ),
    )

    user_low_id: Mapped[int] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), primary_key=True)
    user_high_id: Mapped[int] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), primary_key=True)
    requested_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    user_low: Mapped[User] = relationship(foreign_keys=[user_low_id])
    user_high: Mapped[User] = relationship(foreign_keys=[user_high_id])
    requested_by: Mapped[User | None] = relationship(foreign_keys=[requested_by_user_id])
