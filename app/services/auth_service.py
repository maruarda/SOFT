"""Cadastro e autenticação. A identidade usada pelo resto do site vem só da sessão."""

import hashlib
import hmac
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from flask import current_app
from sqlalchemy import delete, func, select
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ..models import LoginAttempt, User

# SE07: após 5 falhas em 15 minutos para o mesmo e-mail+IP, o login fica bloqueado até a janela passar.
MAX_FALHAS = 5
JANELA = timedelta(minutes=15)

# Hash fictício para que e-mail inexistente custe o mesmo tempo que senha errada (SE07).
_DUMMY_HASH = generate_password_hash("senha-ficticia-para-tempo-constante")


class EmailInUseError(Exception):
    pass


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip())


def find_by_email(email: str) -> User | None:
    return db.session.scalars(select(User).where(User.email == normalize_email(email))).first()


def register_user(name: str, email: str, password: str, avatar_id: int) -> User:
    email = normalize_email(email)
    if find_by_email(email) is not None:
        raise EmailInUseError
    user = User(
        name=normalize_name(name),
        email=email,
        avatar_id=avatar_id,
    )
    user.set_password(password)
    db.session.add(user)
    return user


def authenticate(email: str, password: str) -> User | None:
    user = find_by_email(email)
    if user is None:
        check_password_hash(_DUMMY_HASH, password or "")
        return None
    return user if user.check_password(password or "") else None


def safe_next_url(target: str | None) -> str | None:
    """Aceita apenas caminhos internos (evita redirecionamento aberto)."""
    if not target or "\\" in target or not target.startswith("/") or target.startswith("//"):
        return None
    partes = urlsplit(target)
    if partes.scheme or partes.netloc:
        return None
    return target


def _attempt_key(email: str, ip: str | None) -> str:
    """HMAC-SHA256 com a SECRET_KEY: sem a chave, não dá para descobrir o e-mail testando candidatos."""
    chave = (current_app.config.get("SECRET_KEY") or "").encode()
    mensagem = f"{normalize_email(email)}|{ip or ''}".encode()
    return hmac.new(chave, mensagem, hashlib.sha256).hexdigest()


def _agora() -> datetime:
    return datetime.now(UTC)


def is_blocked(email: str, ip: str | None) -> bool:
    stmt = (
        select(func.count())
        .select_from(LoginAttempt)
        .where(LoginAttempt.key_hash == _attempt_key(email, ip), LoginAttempt.created_at >= _agora() - JANELA)
    )
    return (db.session.scalar(stmt) or 0) >= MAX_FALHAS


def register_failure(email: str, ip: str | None) -> None:
    db.session.execute(delete(LoginAttempt).where(LoginAttempt.created_at < _agora() - timedelta(days=1)))
    db.session.add(LoginAttempt(key_hash=_attempt_key(email, ip)))


def clear_failures(email: str, ip: str | None) -> None:
    db.session.execute(delete(LoginAttempt).where(LoginAttempt.key_hash == _attempt_key(email, ip)))
