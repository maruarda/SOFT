"""Lançamento, edição e exclusão de itens (IT01–IT07)."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..forms.confirmacao import ConfirmacaoForm
from ..forms.item import ItemEditForm, ItemForm
from ..services import item_service, racha_service

bp = Blueprint("items", __name__, url_prefix="/rachas/<int:racha_id>/itens")

MSG_FECHADO = "Este racha está fechado e não aceita novos itens."


def _voltar(racha_id: int):
    return redirect(url_for("rachas.detalhe", racha_id=racha_id, aba="itens"))


def _escolhas(opcoes):
    return [(o.user.id, o.user.name) for o in opcoes]


@bp.route("/novo", methods=["GET", "POST"])
@login_required
def novo(racha_id: int):
    racha = racha_service.get_racha_for_member(racha_id, current_user.id)
    if not racha.is_open:
        flash(MSG_FECHADO, "warning")
        return redirect(url_for("rachas.detalhe", racha_id=racha.id))

    # Padrão do Seminario: a rota prepara as opções; o template só as percorre.
    opcoes = item_service.people_options(racha, current_user.id)
    form = ItemForm()
    form.payer_id.choices = _escolhas(opcoes)
    form.participants.choices = _escolhas(opcoes)
    if request.method == "GET":
        form.payer_id.data = current_user.id
        form.participants.data = [o.user.id for o in opcoes if not o.novo]

    if form.validate_on_submit():
        try:
            item = item_service.create_item(
                racha,
                author_id=current_user.id,
                name=form.name.data,
                valor_texto=form.valor.data,
                payer_id=form.payer_id.data,
                participant_ids=form.participants.data,
            )
            db.session.commit()
        except item_service.ItemError as erro:
            db.session.rollback()
            flash(str(erro), "danger")
        else:
            flash(f"Item “{item.name}” lançado.", "success")
            return _voltar(racha.id)

    return render_template(
        "items/form.html",
        form=form,
        racha=racha,
        item=None,
        opcoes_por_id={o.user.id: o for o in opcoes},
        ha_novos=any(o.novo for o in opcoes),
    )


@bp.route("/<int:item_id>/editar", methods=["GET", "POST"])
@login_required
def editar(racha_id: int, item_id: int):
    racha = racha_service.get_racha_for_member(racha_id, current_user.id)
    item = item_service.get_item_in_racha(racha.id, item_id)
    motivo = item_service.lock_reason(racha)
    if motivo:
        flash(motivo, "warning")
        return _voltar(racha.id)

    opcoes = item_service.people_options(racha, current_user.id)
    form = ItemEditForm()
    form.participants.choices = _escolhas(opcoes)
    if request.method == "GET":
        form.name.data = item.name
        form.valor.data = f"{item.total_cents // 100},{item.total_cents % 100:02d}"
        form.participants.data = [cota.user_id for cota in item.shares]

    if form.validate_on_submit():
        try:
            item_service.update_item(racha, item, current_user.id, form.name.data, form.valor.data,
                                     form.participants.data)
            db.session.commit()
        except item_service.ItemError as erro:
            db.session.rollback()
            flash(str(erro), "danger")
        else:
            flash(f"Item “{item.name}” atualizado. Cotas e saldos foram recalculados.", "success")
            return _voltar(racha.id)

    return render_template(
        "items/form.html",
        form=form,
        racha=racha,
        item=item,
        opcoes_por_id={o.user.id: o for o in opcoes},
        ha_novos=any(o.novo for o in opcoes),
    )


@bp.route("/<int:item_id>/excluir", methods=["GET", "POST"])
@login_required
def excluir(racha_id: int, item_id: int):
    racha = racha_service.get_racha_for_member(racha_id, current_user.id)
    item = item_service.get_item_in_racha(racha.id, item_id)
    motivo = item_service.lock_reason(racha)
    if motivo:
        flash(motivo, "warning")
        return _voltar(racha.id)
    form = ConfirmacaoForm()
    if form.validate_on_submit():
        nome = item.name
        try:
            item_service.delete_item(racha, item)
            db.session.commit()
        except item_service.ItemError as erro:
            db.session.rollback()
            flash(str(erro), "danger")
        else:
            flash(f"Item “{nome}” excluído. Os saldos foram recalculados.", "success")
        return _voltar(racha.id)
    return render_template("items/excluir.html", racha=racha, item=item, form=form)
