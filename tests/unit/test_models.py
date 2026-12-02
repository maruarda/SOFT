"""Testes unitários das classes de domínio (sem banco e sem HTTP).

Métodos críticos: User.set_password/check_password (segurança da conta) e as propriedades de Racha
e SaldoPessoa, que decidem o que a interface mostra e se itens podem ser alterados.
"""

import pytest

from app.models import Racha, User
from app.models.racha import ABERTO, FECHADO
from app.services.balance_service import SaldoPessoa

SENHA = "senha-de-teste-123"


@pytest.fixture()
def usuario():
    return User(id=1, name="Ana Souza", email="ana@example.com", avatar_id=1)


def test_senha_guardada_so_como_hash(usuario):
    usuario.set_password(SENHA)
    assert usuario.password_hash != SENHA
    assert SENHA not in usuario.password_hash


def test_senha_correta_e_incorreta(usuario):
    usuario.set_password(SENHA)
    assert usuario.check_password(SENHA) is True
    assert usuario.check_password("senha-errada-123") is False
    assert usuario.check_password("") is False


def test_hash_tem_sal_diferente_a_cada_vez(usuario):
    outro = User(id=2, name="Bia Lima", email="bia@example.com", avatar_id=2)
    usuario.set_password(SENHA)
    outro.set_password(SENHA)
    assert usuario.password_hash != outro.password_hash


def test_primeiro_nome(usuario):
    assert usuario.first_name == "Ana"
    assert User(name="Caio").first_name == "Caio"


def test_repr_nao_expoe_email(usuario):
    assert "example.com" not in repr(usuario)


def test_racha_sem_localizacao():
    racha = Racha(name="Churrasco de sábado", status=ABERTO)
    assert racha.has_location is False
    assert racha.map_url is None


def test_racha_com_localizacao_monta_link_do_mapa():
    racha = Racha(name="Praia", status=ABERTO, latitude=-15.794, longitude=-47.882)
    assert racha.has_location is True
    assert racha.map_url.startswith("https://www.openstreetmap.org/?mlat=-15.794&mlon=-47.882")


@pytest.mark.parametrize(("nome", "iniciais"), [("Churrasco de sábado", "CD"), ("praia", "P"), ("a b c", "AB")])
def test_iniciais_do_racha(nome, iniciais):
    assert Racha(name=nome).initials == iniciais


def test_racha_aberto_e_fechado():
    assert Racha(name="X", status=ABERTO).is_open is True
    assert Racha(name="X", status=FECHADO).is_open is False


@pytest.mark.parametrize(
    ("pago", "consumido", "enviado", "recebido", "saldo"),
    [
        (10_000, 3_334, 0, 0, 6_666),  # Ana pagou R$ 100 para três
        (0, 3_333, 0, 0, -3_333),  # Bia só consumiu
        (0, 3_333, 3_333, 0, 0),  # Bia acertou com Ana
        (10_000, 3_334, 0, 3_333, 3_333),  # Ana recebeu de Bia
    ],
)
def test_saldo_da_pessoa(pago, consumido, enviado, recebido, saldo):
    linha = SaldoPessoa(user=None, paid_cents=pago, consumed_cents=consumido, sent_cents=enviado,
                        received_cents=recebido)
    assert linha.balance_cents == saldo
