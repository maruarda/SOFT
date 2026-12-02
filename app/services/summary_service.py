"""Resumo pessoal entre rachas: "a receber" e "a pagar" (RE01–RE04).

Calculado sempre para o usuário da sessão. Não há compensação entre rachas diferentes:
crédito num racha e débito em outro aparecem em seus respectivos totais.
"""

from dataclasses import dataclass, field

from sqlalchemy import select

from ..extensions import db
from ..models import Racha, RachaMember, User
from . import balance_service


@dataclass
class LinhaResumo:
    racha: Racha
    outra_pessoa: User
    amount_cents: int


@dataclass
class ResumoPessoal:
    to_receive_cents: int = 0
    to_pay_cents: int = 0
    receber: list[LinhaResumo] = field(default_factory=list)
    pagar: list[LinhaResumo] = field(default_factory=list)


def summary_for_user(user_id: int) -> ResumoPessoal:
    resumo = ResumoPessoal()
    rachas = db.session.scalars(
        select(Racha)
        .join(RachaMember, RachaMember.racha_id == Racha.id)
        .where(RachaMember.user_id == user_id)
        .order_by(Racha.created_at.desc(), Racha.id.desc())
    ).all()
    for racha in rachas:
        saldos = balance_service.balance_map(racha.id)
        meu = saldos.get(user_id, 0)
        if meu > 0:
            resumo.to_receive_cents += meu
        elif meu < 0:
            resumo.to_pay_cents += -meu
        if meu == 0:
            continue
        for devedor, credor, valor in balance_service.pair_balances(saldos):
            if credor == user_id:
                resumo.receber.append(LinhaResumo(racha, db.session.get(User, devedor), valor))
            elif devedor == user_id:
                resumo.pagar.append(LinhaResumo(racha, db.session.get(User, credor), valor))
    return resumo
