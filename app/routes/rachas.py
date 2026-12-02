"""Criar, listar e abrir rachas (RA01, RA04, RA07)."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..forms.confirmacao import ConfirmacaoForm, ExcluirRachaForm
from ..forms.racha import RachaForm
from ..services import balance_service, item_service, racha_service, settlement_service
from ..ui_config import ABAS_RACHA

bp = Blueprint("rachas", __name__, url_prefix="/rachas")

ABAS = tuple(aba["chave"] for aba in ABAS_RACHA)


@bp.get("")
@login_required
def lista():
    filtro = request.args.get("status", "todos")
    if filtro not in racha_service.STATUS_FILTROS:
        filtro = "todos"
    return render_template(
        "rachas/lista.html",
        filtro=filtro,
        rachas=racha_service.list_rachas_for_user(current_user.id, filtro),
    )


@bp.route("/novo", methods=["GET", "POST"])
@login_required
def novo():
    form = RachaForm()
    if form.validate_on_submit():
        try:
            lat, lng = racha_service.parse_coords(form.latitude.data, form.longitude.data)
        except racha_service.CoordenadaError as erro:
            flash(str(erro), "danger")
        else:
            racha = racha_service.create_racha(current_user, form.name.data, form.place_name.data, lat, lng)
            db.session.commit()
            flash("Racha criado. Agora é só lançar os itens.", "success")
            return redirect(url_for("rachas.detalhe", racha_id=racha.id))
    return render_template("rachas/novo.html", form=form)


@bp.get("/<int:racha_id>")
@login_required
def detalhe(racha_id: int):
    racha = racha_service.get_racha_for_member(racha_id, current_user.id)
    aba = request.args.get("aba", ABAS[0])
    if aba not in ABAS:
        aba = ABAS[0]
    saldos = balance_service.balances_for_racha(racha.id)
    return render_template(
        "rachas/detalhe.html",
        racha=racha,
        aba=aba,
        saldos=saldos,
        meu_saldo=next((s.balance_cents for s in saldos if s.user.id == current_user.id), 0),
        itens_bloqueados=settlement_service.has_settlements(racha.id),
        motivo_bloqueio=item_service.lock_reason(racha),
        membros=racha_service.list_members(racha.id),
        itens=item_service.list_items(racha.id),
        total_cents=item_service.racha_total(racha.id),
        sou_dono=racha.owner_id == current_user.id,
    )


@bp.route("/<int:racha_id>/fechar", methods=["GET", "POST"])
@login_required
def fechar(racha_id: int):
    """Só o dono fecha; leitura e recebimentos continuam (RA05)."""
    racha = racha_service.require_owner(racha_id, current_user.id)
    if not racha.is_open:
        flash("Este racha já está fechado.", "info")
        return redirect(url_for("rachas.detalhe", racha_id=racha.id))
    form = ConfirmacaoForm()
    if form.validate_on_submit():
        racha_service.close_racha(racha)
        db.session.commit()
        flash("Racha fechado. Os itens ficam como estão; recebimentos ainda podem ser confirmados.", "success")
        return redirect(url_for("rachas.detalhe", racha_id=racha.id))
    return render_template("rachas/fechar.html", racha=racha, form=form)


@bp.route("/<int:racha_id>/excluir", methods=["GET", "POST"])
@login_required
def excluir(racha_id: int):
    """Exclusão definitiva pelo dono, com caixa de ciência (RA06)."""
    racha = racha_service.require_owner(racha_id, current_user.id)
    form = ExcluirRachaForm()
    if form.validate_on_submit():
        nome = racha.name
        racha_service.delete_racha(racha)
        db.session.commit()
        flash(f"Racha “{nome}” excluído com todos os seus dados.", "success")
        return redirect(url_for("rachas.lista"))
    return render_template(
        "rachas/excluir.html", racha=racha, form=form, contagem=racha_service.deletion_counts(racha.id)
    )
