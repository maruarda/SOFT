"""Busca de contas e lista pessoal de amigos (AM01–AM04)."""

from sqlalchemy import and_, case, or_, select
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Friendship, User

MIN_QUERY = 3
MAX_QUERY = 50
MAX_RESULTS = 10


class FriendError(ValueError):
    """Erro de regra exibível ao usuário."""


def mask_email(email: str) -> str:
    """'ana.souza@example.com' -> 'an***@example.com' (minimização de dados)."""
    local, _, dominio = (email or "").partition("@")
    visivel = local[:2] if len(local) > 2 else local[:1]
    return f"{visivel}***@{dominio}" if dominio else "***"


def _escape_like(termo: str) -> str:
    return termo.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")


def search_users(query: str, current_user_id: int) -> list[User]:
    """Busca por nome ou e-mail com parâmetros vinculados e LIKE escapado (SE03)."""
    termo = (query or "").strip()
    if not MIN_QUERY <= len(termo) <= MAX_QUERY:
        return []
    padrao = f"%{_escape_like(termo)}%"
    stmt = (
        select(User)
        .where(User.id != current_user_id)
        .where(or_(User.name.ilike(padrao, escape="\\"), User.email.ilike(padrao, escape="\\")))
        .order_by(User.name, User.id)
        .limit(MAX_RESULTS)
    )
    return list(db.session.scalars(stmt))


def friend_ids(user_id: int) -> set[int]:
    stmt = select(Friendship.user_low_id, Friendship.user_high_id).where(
        or_(Friendship.user_low_id == user_id, Friendship.user_high_id == user_id),
        Friendship.status == "accepted",
    )
    return {
        high_id if low_id == user_id else low_id
        for low_id, high_id in db.session.execute(stmt)
    }


def list_friends(user_id: int, limit: int | None = None) -> list[User]:
    stmt = (
        select(User)
        .join(
            Friendship,
            or_(
                and_(Friendship.user_low_id == user_id, Friendship.user_high_id == User.id),
                and_(Friendship.user_high_id == user_id, Friendship.user_low_id == User.id),
            ),
        )
        .where(Friendship.status == "accepted")
        .order_by(User.name, User.id)
    )
    if limit is not None:
        stmt = stmt.limit(limit)
    return list(db.session.scalars(stmt))


def count_friends(user_id: int) -> int:
    return len(friend_ids(user_id))


def friendship_states(user_id: int, other_user_ids: list[int]) -> dict[int, str]:
    """Devolve o estado de cada par encontrado, visto pelo usuário da sessão."""
    if not other_user_ids:
        return {}
    stmt = select(Friendship).where(
        or_(
            and_(Friendship.user_low_id == user_id, Friendship.user_high_id.in_(other_user_ids)),
            and_(Friendship.user_high_id == user_id, Friendship.user_low_id.in_(other_user_ids)),
        )
    )
    estados = {}
    for relacao in db.session.scalars(stmt):
        outra_pessoa_id = (
            relacao.user_high_id if relacao.user_low_id == user_id else relacao.user_low_id
        )
        if relacao.status == "accepted":
            estados[outra_pessoa_id] = "accepted"
        elif relacao.requested_by_user_id == user_id:
            estados[outra_pessoa_id] = "outgoing"
        else:
            estados[outra_pessoa_id] = "incoming"
    return estados


def request_friendship(requester_id: int, recipient_id: int) -> tuple[User, str, bool]:
    """Cria ou identifica o convite de um par; não aceita amizade implicitamente."""
    if requester_id == recipient_id:
        raise FriendError("Você não pode convidar a si mesmo.")
    destinatario = db.session.get(User, recipient_id)
    if destinatario is None:
        raise LookupError

    low_id, high_id = sorted((requester_id, recipient_id))
    relacao = db.session.get(Friendship, (low_id, high_id))
    if relacao is not None:
        estado = friendship_states(requester_id, [recipient_id])[recipient_id]
        return destinatario, estado, False

    db.session.add(
        Friendship(
            user_low_id=low_id,
            user_high_id=high_id,
            requested_by_user_id=requester_id,
            status="pending",
        )
    )
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        relacao = db.session.get(Friendship, (low_id, high_id))
        if relacao is None:
            raise
        estado = friendship_states(requester_id, [recipient_id])[recipient_id]
        return destinatario, estado, False
    return destinatario, "outgoing", True


def pending_requests(user_id: int) -> tuple[list[tuple[Friendship, User]], list[tuple[Friendship, User]]]:
    """Retorna convites pendentes recebidos e enviados, acompanhados da outra pessoa."""
    outra_pessoa_id = case(
        (Friendship.user_low_id == user_id, Friendship.user_high_id),
        else_=Friendship.user_low_id,
    )
    stmt = (
        select(Friendship, User)
        .join(User, User.id == outra_pessoa_id)
        .where(
            Friendship.status == "pending",
            or_(Friendship.user_low_id == user_id, Friendship.user_high_id == user_id),
        )
        .order_by(User.name, User.id)
    )
    recebidos: list[tuple[Friendship, User]] = []
    enviados: list[tuple[Friendship, User]] = []
    for relacao, outra_pessoa in db.session.execute(stmt):
        alvo = recebidos if relacao.requested_by_user_id != user_id else enviados
        alvo.append((relacao, outra_pessoa))
    return recebidos, enviados


def _pending_friendship(actor_id: int, other_user_id: int) -> Friendship:
    if actor_id == other_user_id:
        raise LookupError
    low_id, high_id = sorted((actor_id, other_user_id))
    relacao = db.session.get(Friendship, (low_id, high_id))
    if relacao is None or relacao.status != "pending":
        raise LookupError
    return relacao


def accept_friendship(recipient_id: int, requester_id: int) -> None:
    relacao = _pending_friendship(recipient_id, requester_id)
    if relacao.requested_by_user_id == recipient_id:
        raise FriendError("Somente quem recebeu o convite pode aceitá-lo.")
    relacao.status = "accepted"


def decline_friendship(recipient_id: int, requester_id: int) -> None:
    relacao = _pending_friendship(recipient_id, requester_id)
    if relacao.requested_by_user_id == recipient_id:
        raise FriendError("Somente quem recebeu o convite pode recusá-lo.")
    db.session.delete(relacao)


def cancel_friendship_request(requester_id: int, recipient_id: int) -> None:
    relacao = _pending_friendship(requester_id, recipient_id)
    if relacao.requested_by_user_id != requester_id:
        raise FriendError("Somente quem enviou o convite pode cancelá-lo.")
    db.session.delete(relacao)


def create_accepted_friendship(owner_id: int, friend_id: int) -> tuple[User, bool]:
    """Cria uma amizade aceita para os dois usuários; devolve (usuário, criado?)."""
    if owner_id == friend_id:
        raise FriendError("Você não pode adicionar a si mesmo.")
    amigo = db.session.get(User, friend_id)
    if amigo is None:
        raise LookupError
    low_id, high_id = sorted((owner_id, friend_id))
    if db.session.get(Friendship, (low_id, high_id)) is not None:
        return amigo, False
    db.session.add(
        Friendship(
            user_low_id=low_id,
            user_high_id=high_id,
            requested_by_user_id=None,
            status="accepted",
        )
    )
    return amigo, True
