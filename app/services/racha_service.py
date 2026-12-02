"""Rachas e autorização por objeto (RA01, RA03, RA04, RA07, SE01)."""

from dataclasses import dataclass

from flask import abort
from sqlalchemy import func, select

from .. import security_log
from ..extensions import db
from ..models import ABERTO, FECHADO, Racha, RachaMember, User

STATUS_FILTROS = {"abertos": ABERTO, "fechados": FECHADO, "todos": None}


@dataclass
class RachaResumo:
    racha: Racha
    member_count: int


class CoordenadaError(ValueError):
    """Coordenadas inválidas; a mensagem pode ser exibida."""


def parse_coords(latitude: str | None, longitude: str | None) -> tuple[float | None, float | None]:
    """Ambas vazias → sem localização. Senão, ambas válidas e arredondadas a 3 casas (~100 m) (SE12)."""
    lat_txt, lng_txt = (latitude or "").strip(), (longitude or "").strip()
    if not lat_txt and not lng_txt:
        return None, None
    try:
        lat, lng = float(lat_txt), float(lng_txt)
    except ValueError as erro:
        raise CoordenadaError("Localização inválida. Remova-a ou tente de novo.") from erro
    if not (-90 <= lat <= 90 and -180 <= lng <= 180) or lat != lat or lng != lng:
        raise CoordenadaError("Localização fora do intervalo válido. Remova-a ou tente de novo.")
    return round(lat, 3), round(lng, 3)


def create_racha(owner: User, name: str, place_name: str | None,
                 latitude: float | None = None, longitude: float | None = None) -> Racha:
    racha = Racha(owner_id=owner.id, name=name.strip(), place_name=(place_name or "").strip() or None,
                  latitude=latitude, longitude=longitude)
    racha.members.append(RachaMember(user_id=owner.id))
    db.session.add(racha)
    return racha


def is_member(racha_id: int, user_id: int) -> bool:
    return db.session.get(RachaMember, (racha_id, user_id)) is not None


def get_racha_for_member(racha_id: int, user_id: int) -> Racha:
    """Devolve o racha só para membros; os demais recebem 404, sem revelar que ele existe."""
    stmt = (
        select(Racha)
        .join(RachaMember, RachaMember.racha_id == Racha.id)
        .where(Racha.id == racha_id, RachaMember.user_id == user_id)
    )
    racha = db.session.scalars(stmt).first()
    if racha is None:
        security_log.event("acesso_negado_racha", racha_id=racha_id)
        abort(404)
    return racha


def require_owner(racha_id: int, user_id: int) -> Racha:
    racha = get_racha_for_member(racha_id, user_id)
    if racha.owner_id != user_id:
        security_log.event("acesso_negado_dono", racha_id=racha_id)
        abort(404)
    return racha


def list_rachas_for_user(user_id: int, filtro: str = "todos", limit: int | None = None) -> list[RachaResumo]:
    """Rachas de que o usuário é membro: abertos primeiro, mais recentes antes."""
    contagem = (
        select(RachaMember.racha_id, func.count().label("total"))
        .group_by(RachaMember.racha_id)
        .subquery()
    )
    stmt = (
        select(Racha, contagem.c.total)
        .join(RachaMember, RachaMember.racha_id == Racha.id)
        .join(contagem, contagem.c.racha_id == Racha.id)
        .where(RachaMember.user_id == user_id)
        .order_by((Racha.status == ABERTO).desc(), Racha.created_at.desc(), Racha.id.desc())
    )
    status = STATUS_FILTROS.get(filtro)
    if status:
        stmt = stmt.where(Racha.status == status)
    if limit:
        stmt = stmt.limit(limit)
    return [RachaResumo(racha, total) for racha, total in db.session.execute(stmt)]


def count_open_rachas(user_id: int) -> int:
    stmt = (
        select(func.count())
        .select_from(Racha)
        .join(RachaMember, RachaMember.racha_id == Racha.id)
        .where(RachaMember.user_id == user_id, Racha.status == ABERTO)
    )
    return db.session.scalar(stmt) or 0


def list_members(racha_id: int) -> list[User]:
    stmt = (
        select(User)
        .join(RachaMember, RachaMember.user_id == User.id)
        .where(RachaMember.racha_id == racha_id)
        .order_by(User.name, User.id)
    )
    return list(db.session.scalars(stmt))


def add_members(racha: Racha, user_ids: set[int]) -> list[int]:
    """Inclui como membros os usuários que ainda não são; devolve os IDs novos. Sem commit."""
    atuais = {m.user_id for m in racha.members}
    novos = sorted(user_ids - atuais)
    for user_id in novos:
        racha.members.append(RachaMember(user_id=user_id))
    return novos


@dataclass
class ContagemExclusao:
    itens: int
    membros: int
    acertos: int


def close_racha(racha: Racha) -> bool:
    """Fecha o racha (RA05). Devolve False se já estava fechado (ação idempotente). Sem commit."""
    if racha.status == FECHADO:
        return False
    racha.status = FECHADO
    security_log.event("racha_fechado", racha_id=racha.id)
    return True


def deletion_counts(racha_id: int) -> ContagemExclusao:
    from ..models import Item, Settlement  # import local: evita ciclo item_service ↔ racha_service

    def contar(modelo, coluna):
        return db.session.scalar(select(func.count()).select_from(modelo).where(coluna == racha_id)) or 0

    return ContagemExclusao(
        itens=contar(Item, Item.racha_id),
        membros=contar(RachaMember, RachaMember.racha_id),
        acertos=contar(Settlement, Settlement.racha_id),
    )


def delete_racha(racha: Racha) -> None:
    """Exclui o racha e, em cascata no banco, membros, itens, cotas e acertos (RA06). Sem commit."""
    security_log.event("racha_excluido", racha_id=racha.id)
    db.session.delete(racha)
