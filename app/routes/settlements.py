"""Detalhe de consumo de um membro e confirmação de recebimento (FI02–FI05)."""

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..forms.settlement import ConfirmarRecebimentoForm
from ..models import User
from ..services import balance_service, racha_service, settlement_service
from ..services.money import format_brl

bp = Blueprint("settlements", __name__, url_prefix="/rachas/<int:racha_id>")


@bp.get("/membros/<int:user_id>")
@login_required
def membro(racha_id: int, user_id: int):
    racha = racha_service.get_racha_for_member(racha_id, current_user.id)
    if not racha_service.is_member(racha.id, user_id):
        abort(404)
    pessoa = db.session.get(User, user_id)
    saldo = next(linha for linha in balance_service.balances_for_racha(racha.id) if linha.user.id == user_id)
    valor_receber = settlement_service.receivable_amount(racha.id, current_user.id, user_id)
    form = ConfirmarRecebimentoForm(debtor_user_id=user_id, operation_id=settlement_service.new_operation_id())
    return render_template(
        "rachas/membro.html",
        racha=racha,
        pessoa=pessoa,
        saldo=saldo,
        consumo=balance_service.consumption_for(racha.id, user_id),
        pagos=balance_service.items_paid_by(racha.id, user_id),
        valor_receber=valor_receber,
        form=form,
    )


@bp.post("/acertos")
@login_required
def confirmar(racha_id: int):
    racha = racha_service.get_racha_for_member(racha_id, current_user.id)
    form = ConfirmarRecebimentoForm()
    if not form.validate_on_submit():
        abort(400)
    devedor_id = form.debtor_user_id.data
    operacao = form.operation_id.data
    try:
        acerto, _criado = settlement_service.confirm_receipt(racha, current_user.id, devedor_id, operacao)
        db.session.commit()
    except LookupError:
        db.session.rollback()
        abort(404)
    except settlement_service.SettlementError as erro:
        db.session.rollback()
        flash(str(erro), "danger")
        return redirect(url_for("settlements.membro", racha_id=racha.id, user_id=devedor_id))
    except IntegrityError:
        # Dois envios simultâneos com a mesma operação: o banco aceitou só um.
        db.session.rollback()
        acerto = settlement_service.find_by_operation(operacao)
        if acerto is None or acerto.creditor_user_id != current_user.id or acerto.racha_id != racha.id:
            abort(400)
    flash(f"Recebimento de {format_brl(acerto.amount_cents)} de {acerto.debtor.name} registrado.", "success")
    return redirect(url_for("rachas.detalhe", racha_id=racha.id, aba="saldos"))
