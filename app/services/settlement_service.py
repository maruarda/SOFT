"""Confirmação de recebimento externo (FI03–FI05, SE15). O site não movimenta dinheiro."""

import uuid

from sqlalchemy import func, select

from ..extensions import db
from ..models import Racha, Settlement
from . import balance_service, racha_service


class SettlementError(ValueError):
    """Erro de regra exibível ao usuário; nada é gravado."""


def new_operation_id() -> str:
    """Identificador gerado ao exibir o formulário; reenviar o mesmo não duplica o acerto."""
    return str(uuid.uuid4())


def _valid_uuid(valor: str) -> bool:
    try:
        return str(uuid.UUID(valor)) == valor
    except (ValueError, TypeError, AttributeError):
        return False


def has_settlements(racha_id: int) -> bool:
    stmt = select(func.count()).select_from(Settlement).where(Settlement.racha_id == racha_id)
    return (db.session.scalar(stmt) or 0) > 0


def find_by_operation(operation_id: str) -> Settlement | None:
    return db.session.scalars(select(Settlement).where(Settlement.operation_id == operation_id)).first()


def receivable_amount(racha_id: int, creditor_id: int, debtor_id: int) -> int:
    """Quanto o credor pode confirmar agora: min(crédito do credor, débito do devedor); 0 se nada."""
    saldos = balance_service.balance_map(racha_id)
    credito = saldos.get(creditor_id, 0)
    debito = -saldos.get(debtor_id, 0)
    if creditor_id == debtor_id or credito <= 0 or debito <= 0:
        return 0
    return min(credito, debito)


def confirm_receipt(racha: Racha, creditor_id: int, debtor_id: int, operation_id: str) -> tuple[Settlement, bool]:
    """Registra que o credor recebeu do devedor. Devolve (acerto, criado?). Sem commit aqui.

    O valor é sempre recalculado no servidor; o navegador não envia valor (SE02).
    """
    if not _valid_uuid(operation_id):
        raise SettlementError("Formulário inválido. Recarregue a página e tente de novo.")

    existente = find_by_operation(operation_id)
    if existente is not None:
        if existente.racha_id == racha.id and existente.creditor_user_id == creditor_id:
            return existente, False  # reenvio / duplo clique: nada novo (FI04)
        raise SettlementError("Formulário inválido. Recarregue a página e tente de novo.")

    if not racha_service.is_member(racha.id, debtor_id):
        raise LookupError
    valor = receivable_amount(racha.id, creditor_id, debtor_id)
    if valor <= 0:
        raise SettlementError(
            "Só quem tem valor a receber pode confirmar, e apenas de alguém que tem valor a pagar."
        )
    acerto = Settlement(
        racha_id=racha.id,
        debtor_user_id=debtor_id,
        creditor_user_id=creditor_id,
        amount_cents=valor,
        confirmed_by_user_id=creditor_id,
        operation_id=operation_id,
    )
    db.session.add(acerto)
    db.session.flush()

    # R1 (revisao-seguranca.md): dois formulários diferentes enviados ao mesmo tempo podem ter lido o
    # mesmo saldo. No SQLite o segundo INSERT espera o primeiro terminar; aqui, já dentro da transação,
    # a releitura enxerga o acerto concorrente. Se o resultado passou do ponto, a rota desfaz tudo.
    depois = balance_service.balance_map(racha.id)
    if depois.get(debtor_id, 0) > 0 or depois.get(creditor_id, 0) < 0:
        raise SettlementError("Este recebimento já foi registrado por outro envio. Confira os saldos.")
    return acerto, True
