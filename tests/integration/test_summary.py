"""Resumo pessoal: RE01, RE03, RE04."""

from app.services.summary_service import summary_for_user
from tests.conftest import confirmar, criar_racha, lancar_item, tornar_amigos


def test_usuario_sem_rachas_tem_zero(pessoas):
    _, eva_id = pessoas["eva"]
    resumo = summary_for_user(eva_id)
    assert (resumo.to_receive_cents, resumo.to_pay_cents) == (0, 0)
    assert resumo.receber == [] and resumo.pagar == []


def test_rachas_com_sinais_opostos_nao_se_compensam(pessoas):
    ana, ana_id = pessoas["ana"]
    bia, bia_id = pessoas["bia"]
    tornar_amigos(ana, bia_id)
    tornar_amigos(bia, ana_id)
    r1 = criar_racha(ana, "Ana pagou")
    lancar_item(ana, r1, "Pizza", "40,00", ana_id, [ana_id, bia_id])  # Bia deve 20 a Ana
    r2 = criar_racha(bia, "Bia pagou")
    lancar_item(bia, r2, "Cinema", "30,00", bia_id, [ana_id, bia_id])  # Ana deve 15 a Bia
    resumo = summary_for_user(ana_id)
    assert resumo.to_receive_cents == 2000
    assert resumo.to_pay_cents == 1500
    assert [(linha.racha.name, linha.outra_pessoa.id, linha.amount_cents) for linha in resumo.receber] == [
        ("Ana pagou", bia_id, 2000)
    ]
    assert [(linha.racha.name, linha.outra_pessoa.id, linha.amount_cents) for linha in resumo.pagar] == [
        ("Bia pagou", bia_id, 1500)
    ]


def test_resumo_atualiza_apos_acerto(pessoas):
    ana, ana_id = pessoas["ana"]
    _, bia_id = pessoas["bia"]
    tornar_amigos(ana, bia_id)
    racha_id = criar_racha(ana)
    lancar_item(ana, racha_id, "Pizza", "40,00", ana_id, [ana_id, bia_id])
    confirmar(ana, racha_id, bia_id)
    assert summary_for_user(ana_id).to_receive_cents == 0
    assert summary_for_user(bia_id).to_pay_cents == 0
