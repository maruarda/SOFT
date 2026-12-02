from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .user import User, utcnow

ABERTO = "ABERTO"
FECHADO = "FECHADO"


class Racha(db.Model):
    __tablename__ = "racha"
    __table_args__ = (CheckConstraint(f"status IN ('{ABERTO}', '{FECHADO}')", name="status_valido"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    name: Mapped[str] = mapped_column(String(60))
    place_name: Mapped[str | None] = mapped_column(String(120))
    latitude: Mapped[float | None]
    longitude: Mapped[float | None]
    status: Mapped[str] = mapped_column(String(7), default=ABERTO)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    owner: Mapped[User] = relationship(foreign_keys=[owner_id])
    members: Mapped[list["RachaMember"]] = relationship(
        back_populates="racha", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def has_location(self) -> bool:
        return self.latitude is not None and self.longitude is not None

    @property
    def map_url(self) -> str | None:
        """Link externo para o mapa (OpenStreetMap). Montado aqui para não ter URL fixa no template."""
        if not self.has_location:
            return None
        return (f"https://www.openstreetmap.org/?mlat={self.latitude}&mlon={self.longitude}"
                f"#map=16/{self.latitude}/{self.longitude}")

    @property
    def initials(self) -> str:
        partes = self.name.split()
        return "".join(p[0] for p in partes[:2]).upper()

    @property
    def is_open(self) -> bool:
        return self.status == ABERTO


class RachaMember(db.Model):
    """Quem pode ver o racha (RA03). O dono entra na criação; os demais, pelos itens."""

    __tablename__ = "racha_member"

    racha_id: Mapped[int] = mapped_column(ForeignKey("racha.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), primary_key=True)
    joined_at: Mapped[datetime] = mapped_column(default=utcnow)

    racha: Mapped[Racha] = relationship(back_populates="members")
    user: Mapped[User] = relationship()
