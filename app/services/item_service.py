"""Itens do racha: criação transacional, opções de pessoas e listagem (IT01–IT03, IT07, RA03)."""

from dataclasses import dataclass

from flask import abort
from sqlalchemy import func, select

from .. import security_log
from ..extensions import db
from ..models import Item, ItemShare, Racha, User
from . import friend_service, racha_service, settlement_service
from .money import MoneyError, parse_cents
from .split import dividir_igualmente

MAX_PARTICIPANTES = 50


class ItemError(ValueError):
    """Erro de regra exibível ao usuário; nada é gravado."""


@dataclass
class PessoaOpcao:
    """Pessoa que pode pagar ou participar de um item; `novo` = ainda não é membro do racha."""

    user: User
    novo: bool


@dataclass
class ItemResumo:
    """Linha da aba Itens, já pronta para o template percorrer."""

    id: int
    name: str
    payer: User
    participant_count: int
    total_cents: int


def people_options(racha: Racha, author_id: int) -> list[PessoaOpcao]:
    """Membros do racha ∪ amigos de quem lança o item (IT02). Quem lança aparece primeiro."""
    membros = {u.id: u for u in racha_service.list_members(racha.id)}
    amigos = {u.id: u for u in friend_service.list_friends(author_id)}
    todos = {**amigos, **membros}
    ordenados = sorted(todos.values(), key=lambda u: (u.id != author_id, u.name.casefold(), u.id))
    return [PessoaOpcao(u, u.id not in membros) for u in ordenados]


def _validar(
    racha: Racha,
    author_id: int,
    name: str,
    valor_texto: str,
    participant_ids: list[int],
    payer_id: int | None,
) -> tuple[str, int, dict[int, int]]:
    """Regras comuns a criar e editar. Devolve (nome, total, cotas) ou levanta ItemError."""
    if not racha.is_open:
        raise ItemError("Este racha está fechado: os itens não podem ser criados nem alterados.")

    nome = " ".join((name or "").split())
    if not 1 <= len(nome) <= 60:
        raise ItemError("Dê um nome de 1 a 60 caracteres ao item.")

    try:
        total = parse_cents(valor_texto)
    except MoneyError as erro:
        raise ItemError(str(erro)) from erro

    permitidos = {opcao.user.id for opcao in people_options(racha, author_id)}
    if payer_id is not None and payer_id not in permitidos:
        raise ItemError("Escolha quem pagou entre você, seus amigos e as pessoas do racha.")

    participantes = list(participant_ids or [])
    if not participantes:
        raise ItemError("Marque ao menos uma pessoa que divide o item.")
    if len(participantes) != len(set(participantes)):
        raise ItemError("Há participantes repetidos.")
    if len(participantes) > MAX_PARTICIPANTES:
        raise ItemError(f"Um item pode ter no máximo {MAX_PARTICIPANTES} participantes.")
    if not set(participantes) <= permitidos:
        raise ItemError("Há participantes que não são seus amigos nem pessoas do racha.")
    if total < len(participantes):
        raise ItemError("O valor precisa ser de pelo menos R$ 0,01 por participante.")

    return nome, total, dividir_igualmente(total, participantes)


def create_item(
    racha: Racha,
    author_id: int,
    name: str,
    valor_texto: str,
    payer_id: int,
    participant_ids: list[int],
) -> Item:
    """Valida tudo antes de gravar; item, cotas e novos membros entram juntos (sem commit aqui).

    O navegador só envia nome, valor, pagador e participantes: cotas e membros são
    calculados aqui (SE02). Qualquer ID fora das opções permitidas é rejeitado.
    """
    nome, total, cotas = _validar(racha, author_id, name, valor_texto, participant_ids, payer_id)

    # A partir daqui só há gravação; erros de banco fazem a rota desfazer tudo (rollback).
    racha_service.add_members(racha, {payer_id, *cotas})
    item = Item(racha_id=racha.id, payer_user_id=payer_id, name=nome, total_cents=total)
    item.shares = [ItemShare(user_id=uid, amount_cents=valor) for uid, valor in cotas.items()]
    db.session.add(item)
    db.session.flush()
    return item


def get_item_in_racha(racha_id: int, item_id: int) -> Item:
    """O item só é encontrado dentro do racha informado na URL (SE01)."""
    item = db.session.scalars(select(Item).where(Item.id == item_id, Item.racha_id == racha_id)).first()
    if item is None:
        abort(404)
    return item


def lock_reason(racha: Racha) -> str | None:
    """Motivo pelo qual os itens não podem ser editados/excluídos, ou None se podem (IT05, IT06)."""
    if not racha.is_open:
        return "Este racha está fechado: os itens não podem mais ser alterados."
    if settlement_service.has_settlements(racha.id):
        return "Já há recebimento confirmado neste racha, por isso os itens não podem mais ser alterados."
    return None


def update_item(racha: Racha, item: Item, author_id: int, name: str, valor_texto: str,
                participant_ids: list[int]) -> Item:
    """Altera nome, valor e participantes; o pagador continua o original (como no Android). Sem commit."""
    motivo = lock_reason(racha)
    if motivo:
        raise ItemError(motivo)
    nome, total, cotas = _validar(racha, author_id, name, valor_texto, participant_ids, payer_id=None)
    racha_service.add_members(racha, set(cotas))
    item.name = nome
    item.total_cents = total
    item.shares.clear()
    db.session.flush()  # remove as cotas antigas antes de inserir as novas (mesma chave)
    item.shares.extend(ItemShare(user_id=uid, amount_cents=valor) for uid, valor in cotas.items())
    db.session.flush()
    return item


def delete_item(racha: Racha, item: Item) -> None:
    """Exclui o item e suas cotas. Quem entrou no racha por ele continua membro. Sem commit."""
    motivo = lock_reason(racha)
    if motivo:
        raise ItemError(motivo)
    security_log.event("item_excluido", racha_id=racha.id, item_id=item.id)
    db.session.delete(item)
    db.session.flush()


def list_items(racha_id: int) -> list[ItemResumo]:
    """Itens do racha, mais recentes primeiro, com nº de participantes calculado no banco."""
    contagem = (
        select(ItemShare.item_id, func.count().label("total"))
        .group_by(ItemShare.item_id)
        .subquery()
    )
    stmt = (
        select(Item, contagem.c.total)
        .join(contagem, contagem.c.item_id == Item.id)
        .where(Item.racha_id == racha_id)
        .order_by(Item.created_at.desc(), Item.id.desc())
    )
    return [
        ItemResumo(item.id, item.name, item.payer, total, item.total_cents)
        for item, total in db.session.execute(stmt)
    ]


def racha_total(racha_id: int) -> int:
    """Soma dos itens existentes no racha, em centavos (IT07)."""
    stmt = select(func.coalesce(func.sum(Item.total_cents), 0)).where(Item.racha_id == racha_id)
    return int(db.session.scalar(stmt))
