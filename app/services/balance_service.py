"""Saldos por racha, sempre derivados dos lançamentos persistidos (FI01, FI02).

saldo = total pago − cotas consumidas + acertos enviados − acertos recebidos
A soma dos saldos de um racha é sempre zero.
"""

from dataclasses import dataclass

from sqlalchemy import func, select

from ..extensions import db
from ..models import Item, ItemShare, Settlement, User
from . import racha_service


@dataclass
class SaldoPessoa:
    user: User
    paid_cents: int
    consumed_cents: int
    sent_cents: int
    received_cents: int

    @property
    def balance_cents(self) -> int:
        return self.paid_cents - self.consumed_cents + self.sent_cents - self.received_cents


@dataclass
class ConsumoLinha:
    item_name: str
    payer: User
    share_cents: int
    total_cents: int


def _somas(stmt) -> dict[int, int]:
    return {user_id: int(total) for user_id, total in db.session.execute(stmt)}


def balances_for_racha(racha_id: int) -> list[SaldoPessoa]:
    """Uma linha por membro (inclusive quem está com saldo zero), em ordem de nome."""
    pagos = _somas(
        select(Item.payer_user_id, func.sum(Item.total_cents))
        .where(Item.racha_id == racha_id)
        .group_by(Item.payer_user_id)
    )
    consumos = _somas(
        select(ItemShare.user_id, func.sum(ItemShare.amount_cents))
        .join(Item, Item.id == ItemShare.item_id)
        .where(Item.racha_id == racha_id)
        .group_by(ItemShare.user_id)
    )
    enviados = _somas(
        select(Settlement.debtor_user_id, func.sum(Settlement.amount_cents))
        .where(Settlement.racha_id == racha_id)
        .group_by(Settlement.debtor_user_id)
    )
    recebidos = _somas(
        select(Settlement.creditor_user_id, func.sum(Settlement.amount_cents))
        .where(Settlement.racha_id == racha_id)
        .group_by(Settlement.creditor_user_id)
    )
    return [
        SaldoPessoa(
            user=membro,
            paid_cents=pagos.get(membro.id, 0),
            consumed_cents=consumos.get(membro.id, 0),
            sent_cents=enviados.get(membro.id, 0),
            received_cents=recebidos.get(membro.id, 0),
        )
        for membro in racha_service.list_members(racha_id)
    ]


def balance_map(racha_id: int) -> dict[int, int]:
    """{user_id: saldo em centavos} — base para acertos e resumo."""
    return {linha.user.id: linha.balance_cents for linha in balances_for_racha(racha_id)}


def consumption_for(racha_id: int, user_id: int) -> list[ConsumoLinha]:
    """Itens que a pessoa divide no racha, com quem pagou e a cota dela (FI02)."""
    stmt = (
        select(Item, ItemShare.amount_cents)
        .join(ItemShare, ItemShare.item_id == Item.id)
        .where(Item.racha_id == racha_id, ItemShare.user_id == user_id)
        .order_by(Item.created_at.desc(), Item.id.desc())
    )
    return [ConsumoLinha(item.name, item.payer, cota, item.total_cents) for item, cota in db.session.execute(stmt)]


def items_paid_by(racha_id: int, user_id: int) -> list[Item]:
    stmt = (
        select(Item)
        .where(Item.racha_id == racha_id, Item.payer_user_id == user_id)
        .order_by(Item.created_at.desc(), Item.id.desc())
    )
    return list(db.session.scalars(stmt))


def pair_balances(saldos: dict[int, int]) -> list[tuple[int, int, int]]:
    """Pareamento guloso e determinístico: [(devedor, credor, centavos)]. Não cria lançamentos.

    Credores e devedores em ordem de valor absoluto decrescente; empate pelo menor ID.
    """
    credores = sorted(((v, uid) for uid, v in saldos.items() if v > 0), key=lambda t: (-t[0], t[1]))
    devedores = sorted(((-v, uid) for uid, v in saldos.items() if v < 0), key=lambda t: (-t[0], t[1]))
    pares: list[tuple[int, int, int]] = []
    i = j = 0
    credito = credores[0][0] if credores else 0
    debito = devedores[0][0] if devedores else 0
    while i < len(credores) and j < len(devedores):
        valor = min(credito, debito)
        pares.append((devedores[j][1], credores[i][1], valor))
        credito -= valor
        debito -= valor
        if credito == 0:
            i += 1
            credito = credores[i][0] if i < len(credores) else 0
        if debito == 0:
            j += 1
            debito = devedores[j][0] if j < len(devedores) else 0
    return pares
