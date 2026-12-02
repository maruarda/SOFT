"""Busca de usuários e fluxo de convites de amizade (AM01–AM04)."""

from collections.abc import Callable

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..forms.friend import AdicionarAmigoForm
from ..services import friend_service

bp = Blueprint("friends", __name__, url_prefix="/amigos")


@bp.get("")
@login_required
def index():
    consulta = (request.args.get("q") or "").strip()[: friend_service.MAX_QUERY]
    curta = bool(consulta) and len(consulta) < friend_service.MIN_QUERY
    resultados = friend_service.search_users(consulta, current_user.id) if consulta else []
    estados_relacoes = friend_service.friendship_states(
        current_user.id,
        [pessoa.id for pessoa in resultados],
    )
    convites_recebidos, convites_enviados = friend_service.pending_requests(current_user.id)
    return render_template(
        "friends/index.html",
        consulta=consulta,
        curta=curta,
        resultados=resultados,
        estados_relacoes=estados_relacoes,
        convites_recebidos=convites_recebidos,
        convites_enviados=convites_enviados,
        amigos=friend_service.list_friends(current_user.id),
        mask_email=friend_service.mask_email,
        form=AdicionarAmigoForm(),
    )


@bp.post("")
@login_required
def adicionar():
    form = AdicionarAmigoForm()
    consulta = (request.form.get("q") or "").strip()[: friend_service.MAX_QUERY]
    if not form.validate_on_submit():
        abort(400)
    try:
        amigo, estado, criado = friend_service.request_friendship(current_user.id, form.friend_id.data)
    except LookupError:
        abort(404)
    except friend_service.FriendError as erro:
        flash(str(erro), "danger")
    else:
        db.session.commit()
        if estado == "accepted":
            flash(f"{amigo.name} já está na sua lista de amigos.", "info")
        elif estado == "incoming":
            flash(f"{amigo.name} já enviou um convite. Confira os convites recebidos.", "info")
        elif criado:
            flash(f"Convite enviado para {amigo.name}.", "success")
        else:
            flash(f"Você já enviou um convite para {amigo.name}.", "info")
    return redirect(url_for("friends.index", q=consulta or None))


def _alterar_convite(other_user_id: int, operacao: Callable[[int, int], None], mensagem: str):
    try:
        operacao(current_user.id, other_user_id)
    except LookupError:
        abort(404)
    except friend_service.FriendError as erro:
        flash(str(erro), "warning")
    else:
        db.session.commit()
        flash(mensagem, "success")
    return redirect(url_for("friends.index"))


@bp.post("/convites/<int:requester_id>/aceitar")
@login_required
def aceitar_convite(requester_id: int):
    return _alterar_convite(
        requester_id,
        friend_service.accept_friendship,
        "Convite aceito. Agora vocês são amigos.",
    )


@bp.post("/convites/<int:requester_id>/recusar")
@login_required
def recusar_convite(requester_id: int):
    return _alterar_convite(
        requester_id,
        friend_service.decline_friendship,
        "Convite recusado.",
    )


@bp.post("/convites/<int:recipient_id>/cancelar")
@login_required
def cancelar_convite(recipient_id: int):
    return _alterar_convite(
        recipient_id,
        friend_service.cancel_friendship_request,
        "Convite cancelado.",
    )
