"""Ciclo de vida do convite de amizade chamando o serviço diretamente (sem HTTP).

Crítico porque só amigos e membros podem ser incluídos em itens (RN03): um convite aceito por
quem não devia abriria o acesso a dados de terceiros.
"""

import pytest

from app.models import User
from app.services import friend_service
from app.services.friend_service import FriendError


@pytest.fixture()
def ana_bia(db):
    ana = User(name="Ana Souza", email="ana@example.com", avatar_id=1)
    bia = User(name="Bia Lima", email="bia@example.com", avatar_id=2)
    for pessoa in (ana, bia):
        pessoa.set_password("senha-de-teste-123")
        db.session.add(pessoa)
    db.session.commit()
    return ana.id, bia.id


def test_estados_do_convite_para_cada_lado(db, ana_bia):
    ana, bia = ana_bia
    friend_service.request_friendship(ana, bia)
    assert friend_service.friendship_states(ana, [bia]) == {bia: "outgoing"}
    assert friend_service.friendship_states(bia, [ana]) == {ana: "incoming"}
    friend_service.accept_friendship(bia, ana)
    assert friend_service.friendship_states(ana, [bia]) == {bia: "accepted"}
    assert friend_service.friend_ids(ana) == {bia}


def test_quem_enviou_nao_pode_aceitar_nem_recusar(db, ana_bia):
    ana, bia = ana_bia
    friend_service.request_friendship(ana, bia)
    with pytest.raises(FriendError):
        friend_service.accept_friendship(ana, bia)
    with pytest.raises(FriendError):
        friend_service.decline_friendship(ana, bia)


def test_quem_recebeu_nao_pode_cancelar(db, ana_bia):
    ana, bia = ana_bia
    friend_service.request_friendship(ana, bia)
    with pytest.raises(FriendError):
        friend_service.cancel_friendship_request(bia, ana)


def test_acao_sobre_si_mesmo_ou_convite_inexistente(db, ana_bia):
    ana, bia = ana_bia
    with pytest.raises(LookupError):
        friend_service.accept_friendship(ana, ana)
    with pytest.raises(LookupError):
        friend_service.accept_friendship(bia, ana)  # não há convite


def test_amizade_aceita_direta_valida_entradas(db, ana_bia):
    ana, bia = ana_bia
    with pytest.raises(FriendError):
        friend_service.create_accepted_friendship(ana, ana)
    with pytest.raises(LookupError):
        friend_service.create_accepted_friendship(ana, 9_999)
    assert friend_service.create_accepted_friendship(ana, bia)[1] is True
    assert friend_service.create_accepted_friendship(bia, ana)[1] is False
