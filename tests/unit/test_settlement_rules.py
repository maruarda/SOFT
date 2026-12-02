"""Testes unitários das regras de acerto e de bloqueio de itens, isolando o banco com dublês (mocks).

São os métodos mais críticos do projeto: decidem quanto dinheiro é dado como pago (receivable_amount)
e se um acerto pode ser gravado (confirm_receipt). Um erro aqui altera saldos de pessoas reais.
"""

import uuid

import pytest

from app.models import Racha
from app.models.racha import ABERTO, FECHADO
from app.services import balance_service, item_service, settlement_service
from app.services.settlement_service import SettlementError, confirm_receipt, receivable_amount

ANA, BIA, CAIO = 1, 2, 3


@pytest.fixture()
def saldos(monkeypatch):
    """Substitui o cálculo de saldos (que lê o banco) por um dicionário controlado pelo teste."""
    valores = {}
    monkeypatch.setattr(balance_service, "balance_map", lambda _racha_id: dict(valores))
    return valores


def test_credor_recebe_o_menor_entre_credito_e_debito(saldos):
    saldos.update({ANA: 6_666, BIA: -3_333, CAIO: -3_333})
    assert receivable_amount(1, ANA, BIA) == 3_333


def test_valor_limitado_pelo_credito_do_credor(saldos):
    saldos.update({ANA: 1_000, BIA: -5_000, CAIO: 4_000})
    assert receivable_amount(1, ANA, BIA) == 1_000


@pytest.mark.parametrize(
    ("estado", "credor", "devedor"),
    [
        ({ANA: 0, BIA: 0}, ANA, BIA),  # tudo quitado
        ({ANA: -100, BIA: 100}, ANA, BIA),  # "credor" na verdade deve
        ({ANA: 100, BIA: 100, CAIO: -200}, ANA, BIA),  # "devedor" na verdade tem a receber
        ({ANA: 100, BIA: -100}, ANA, ANA),  # a mesma pessoa
        ({ANA: 100}, ANA, 99),  # devedor fora do racha
    ],
)
def test_nada_a_receber(saldos, estado, credor, devedor):
    saldos.update(estado)
    assert receivable_amount(1, credor, devedor) == 0


@pytest.mark.parametrize("operation_id", ["", "abc", "123", None, str(uuid.uuid4()).upper()])
def test_operation_id_invalido_e_recusado_antes_do_banco(operation_id):
    racha = Racha(id=1, name="X", status=ABERTO)
    with pytest.raises(SettlementError):
        confirm_receipt(racha, ANA, BIA, operation_id)


def test_operation_id_novo_e_um_uuid_unico():
    a, b = settlement_service.new_operation_id(), settlement_service.new_operation_id()
    assert a != b
    assert str(uuid.UUID(a)) == a


def test_racha_fechado_bloqueia_itens():
    racha = Racha(id=1, name="X", status=FECHADO)
    assert "fechado" in item_service.lock_reason(racha)


def test_racha_com_acerto_bloqueia_itens(monkeypatch):
    monkeypatch.setattr(settlement_service, "has_settlements", lambda _racha_id: True)
    assert "recebimento" in item_service.lock_reason(Racha(id=1, name="X", status=ABERTO))


def test_racha_aberto_sem_acerto_libera_itens(monkeypatch):
    monkeypatch.setattr(settlement_service, "has_settlements", lambda _racha_id: False)
    assert item_service.lock_reason(Racha(id=1, name="X", status=ABERTO)) is None
