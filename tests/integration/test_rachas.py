"""Rachas: RA01, RA04 e detalhe."""

from sqlalchemy import select

from app.models import ABERTO, FECHADO, Racha, RachaMember
from tests.conftest import criar_racha, tornar_amigos


def test_criar_racha_dono_e_primeiro_membro(pessoas, db):
    ana, ana_id = pessoas["ana"]
    racha_id = criar_racha(ana, "  Churrasco   de sábado ", "Casa da Bia")
    racha = db.session.get(Racha, racha_id)
    assert racha.name == "Churrasco de sábado"
    assert racha.status == ABERTO and racha.owner_id == ana_id
    membros = db.session.scalars(select(RachaMember.user_id).where(RachaMember.racha_id == racha_id)).all()
    assert membros == [ana_id]


def test_local_vazio_vira_sem_local(pessoas, db):
    ana, _ = pessoas["ana"]
    racha_id = criar_racha(ana, "Almoço", "")
    assert db.session.get(Racha, racha_id).place_name is None
    assert "Sem local" in ana.get(f"/rachas/{racha_id}").get_data(as_text=True)


def test_nome_vazio_ou_longo_nao_grava(pessoas, db):
    ana, _ = pessoas["ana"]
    for nome in ("", "   ", "x" * 61):
        resp = ana.post("/rachas/novo", data={"name": nome, "place_name": ""})
        assert resp.status_code == 200
    assert db.session.scalars(select(Racha)).all() == []


def test_lista_mostra_so_rachas_do_usuario(pessoas):
    ana, _ = pessoas["ana"]
    bia, _ = pessoas["bia"]
    criar_racha(ana, "Racha da Ana")
    criar_racha(bia, "Racha da Bia")
    html = ana.get("/rachas").get_data(as_text=True)
    assert "Racha da Ana" in html and "Racha da Bia" not in html


def test_filtro_por_status(pessoas, db):
    ana, _ = pessoas["ana"]
    aberto = criar_racha(ana, "Aberto um")
    fechado = criar_racha(ana, "Fechado um")
    db.session.get(Racha, fechado).status = FECHADO
    db.session.commit()
    abertos = ana.get("/rachas?status=abertos").get_data(as_text=True)
    fechados = ana.get("/rachas?status=fechados").get_data(as_text=True)
    assert "Aberto um" in abertos and "Fechado um" not in abertos
    assert "Fechado um" in fechados and "Aberto um" not in fechados
    assert aberto != fechado
    assert ana.get("/rachas?status=qualquer").status_code == 200


def test_detalhe_abas(pessoas):
    ana, _ = pessoas["ana"]
    racha_id = criar_racha(ana)
    assert "Nenhum item lançado" in ana.get(f"/rachas/{racha_id}").get_data(as_text=True)
    saldos = ana.get(f"/rachas/{racha_id}?aba=saldos").get_data(as_text=True)
    assert "Participantes (1)" in saldos


def test_racha_fechado_mostra_aviso(pessoas, db):
    ana, _ = pessoas["ana"]
    racha_id = criar_racha(ana)
    db.session.get(Racha, racha_id).status = FECHADO
    db.session.commit()
    assert "Este racha está fechado" in ana.get(f"/rachas/{racha_id}").get_data(as_text=True)


def test_painel_lista_rachas_e_contadores(pessoas):
    ana, _ = pessoas["ana"]
    criar_racha(ana, "Viagem")
    tornar_amigos(ana, pessoas["bia"][1])
    html = ana.get("/painel").get_data(as_text=True)
    assert "Viagem" in html
    assert "Rachas abertos" in html and "Amigos" in html
