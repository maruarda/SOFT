"""Landing pública e painel do usuário."""

from flask import Blueprint, flash, make_response, redirect, render_template, url_for
from flask_login import current_user, login_required

from ..extensions import db, login_manager
from ..forms.auth import PerfilForm
from ..models import User
from ..services import chart_service, friend_service, racha_service, summary_service
from ..services.money import format_brl
from ..ui_config import stat_card

bp = Blueprint("main", __name__)


@login_manager.user_loader
def _load_user(user_id: str) -> User | None:
    if not user_id.isdigit():
        return None
    return db.session.get(User, int(user_id))


@bp.route("/")
def inicio():
    if current_user.is_authenticated:
        return redirect(url_for("main.painel"))
    return render_template("main/inicio.html")


@bp.route("/painel")
@login_required
def painel():
    total_amigos = friend_service.count_friends(current_user.id)
    # Padrão do Seminario: a rota prepara os cartões; o template só os percorre.
    resumo = summary_service.summary_for_user(current_user.id)
    stat_cards = [
        stat_card("A receber", format_brl(resumo.to_receive_cents), "bi-arrow-down-left", "credit",
                  "Somando todos os seus rachas"),
        stat_card("A pagar", format_brl(resumo.to_pay_cents), "bi-arrow-up-right", "debit",
                  "Somando todos os seus rachas"),
        stat_card("Rachas abertos", racha_service.count_open_rachas(current_user.id), "bi-receipt", "neutral"),
        stat_card("Amigos", total_amigos, "bi-people", "info"),
    ]
    return render_template(
        "main/painel.html",
        stat_cards=stat_cards,
        rachas=racha_service.list_rachas_for_user(current_user.id, limit=5),
        amigos=friend_service.list_friends(current_user.id, limit=5),
        total_amigos=total_amigos,
        resumo=resumo,
    )


@bp.route("/perfil", methods=["GET", "POST"])
@login_required
def perfil():
    """Resumo financeiro do usuário da sessão (RE02–RE04). Nunca recebe ID pela URL."""
    form = PerfilForm(obj=current_user)
    if form.validate_on_submit():
        current_user.name = form.name.data
        current_user.avatar_id = form.avatar_id.data
        db.session.commit()
        flash("Perfil atualizado.", "success")
        return redirect(url_for("main.perfil"))

    resumo = summary_service.summary_for_user(current_user.id)
    stat_cards = [
        stat_card("A receber", format_brl(resumo.to_receive_cents), "bi-arrow-down-left", "credit"),
        stat_card("A pagar", format_brl(resumo.to_pay_cents), "bi-arrow-up-right", "debit"),
    ]
    return render_template("main/perfil.html", resumo=resumo, stat_cards=stat_cards, perfil_form=form)


@bp.get("/graficos/resumo.png")
@login_required
def grafico_resumo():
    """Gráfico "A receber × A pagar" do usuário da sessão (padrão do Seminario: imagem gerada no servidor)."""
    resumo = summary_service.summary_for_user(current_user.id)
    resposta = make_response(chart_service.resumo_png(resumo.to_receive_cents, resumo.to_pay_cents))
    resposta.headers["Content-Type"] = "image/png"
    resposta.headers["Cache-Control"] = "private, no-store"  # dado pessoal: não guardar em cache
    return resposta
