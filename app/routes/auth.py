"""Cadastro, login e logout (ID01–ID04)."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from .. import security_log
from ..extensions import db
from ..forms.auth import CadastroForm, EntrarForm
from ..models import User
from ..services import auth_service
from ..services.friend_service import mask_email

bp = Blueprint("auth", __name__)

MSG_LOGIN_INVALIDO = "E-mail ou senha inválidos."


@bp.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if current_user.is_authenticated:
        return redirect(url_for("main.painel"))
    form = CadastroForm()
    if form.validate_on_submit():
        try:
            auth_service.register_user(
                name=form.name.data,
                email=form.email.data,
                password=form.password.data,
                avatar_id=form.avatar_id.data,
            )
            db.session.commit()
        except auth_service.EmailInUseError:
            db.session.rollback()
            # Mensagem neutra: não confirma de forma explícita quem tem conta (SE07).
            flash("Não foi possível criar a conta com esses dados. Se você já tem conta, entre.", "danger")
        else:
            session["prefill_email"] = auth_service.normalize_email(form.email.data)
            flash("Conta criada. Agora é só entrar.", "success")
            return redirect(url_for("auth.entrar"))
    return render_template("auth/cadastro.html", form=form)


@bp.route("/entrar", methods=["GET", "POST"])
def entrar():
    if current_user.is_authenticated:
        return redirect(url_for("main.painel"))
    form = EntrarForm()
    if request.method == "GET" and not form.email.data:
        form.email.data = session.pop("prefill_email", None)
    if form.validate_on_submit():
        email, ip = form.email.data, request.remote_addr
        if auth_service.is_blocked(email, ip):
            # SE07: mesma mensagem genérica; a senha nem é conferida durante o bloqueio.
            security_log.event("login_bloqueado", email=mask_email(auth_service.normalize_email(email)))
            flash(MSG_LOGIN_INVALIDO, "danger")
            return render_template("auth/entrar.html", form=form)
        user: User | None = auth_service.authenticate(email, form.password.data)
        if user is None:
            auth_service.register_failure(email, ip)
            db.session.commit()
            security_log.event("login_falha", email=mask_email(auth_service.normalize_email(email)))
            flash(MSG_LOGIN_INVALIDO, "danger")
        else:
            auth_service.clear_failures(email, ip)
            db.session.commit()
            destino = auth_service.safe_next_url(request.args.get("next"))
            session.clear()  # SE08: nova sessão a cada login (evita fixação)
            login_user(user)
            session.permanent = True
            security_log.event("login_ok", user_id=user.id)
            return redirect(destino or url_for("main.painel"))
    return render_template("auth/entrar.html", form=form)


@bp.route("/sair", methods=["POST"])
@login_required
def sair():
    security_log.event("logout")
    logout_user()
    session.clear()
    flash("Você saiu da sua conta.", "info")
    return redirect(url_for("auth.entrar"))
