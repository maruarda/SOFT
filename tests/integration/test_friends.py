"""Amizades: AM01–AM04."""

from sqlalchemy import func, select

from app.models import Friendship
from app.services import friend_service
from app.services.friend_service import mask_email


def _total_amizades(db):
    return db.session.scalar(select(func.count()).select_from(Friendship))


def test_busca_por_nome_e_email_sem_o_proprio_usuario(pessoas):
    ana, _ = pessoas["ana"]
    html = ana.get("/amigos?q=Lima").get_data(as_text=True)
    assert "Bia Lima" in html
    html = ana.get("/amigos?q=caio@exa").get_data(as_text=True)
    assert "Caio Rocha" in html
    html = ana.get("/amigos?q=Souza").get_data(as_text=True)
    assert "Nenhuma pessoa encontrada" in html


def test_busca_mostra_email_mascarado(pessoas):
    ana, _ = pessoas["ana"]
    html = ana.get("/amigos?q=bia").get_data(as_text=True)
    assert "bi***@example.com" in html
    assert "bia@example.com" not in html


def test_busca_curta_nao_consulta(pessoas):
    ana, _ = pessoas["ana"]
    html = ana.get("/amigos?q=bi").get_data(as_text=True)
    assert "Digite ao menos 3 caracteres" in html
    assert "Bia Lima" not in html


def test_pedido_fica_pendente_ate_aceite(pessoas, db):
    ana, _ = pessoas["ana"]
    bia, bia_id = pessoas["bia"]
    resp = ana.post("/amigos", data={"friend_id": bia_id, "q": "bia"})
    assert resp.status_code == 302 and "q=bia" in resp.headers["Location"]
    assert "Convite enviado" in ana.get("/amigos?q=bia").get_data(as_text=True)
    assert "Convite recebido" in bia.get("/amigos?q=ana").get_data(as_text=True)
    assert "Convites recebidos" in bia.get("/amigos").get_data(as_text=True)
    assert "Convites enviados" in ana.get("/amigos").get_data(as_text=True)
    assert "Bia Lima" not in ana.get("/painel").get_data(as_text=True)
    assert friend_service.list_friends(bia_id) == []
    assert db.session.scalar(select(Friendship.status)) == "pending"
    assert _total_amizades(db) == 1


def test_pedir_duas_vezes_nao_duplica(pessoas, db):
    ana, _ = pessoas["ana"]
    _, bia_id = pessoas["bia"]
    ana.post("/amigos", data={"friend_id": bia_id})
    ana.post("/amigos", data={"friend_id": bia_id})
    assert _total_amizades(db) == 1
    html = ana.get("/amigos?q=bia").get_data(as_text=True)
    assert "Convite enviado" in html


def test_convite_cruzado_mantem_pedido_recebido_sem_aceitar(pessoas, db):
    ana, ana_id = pessoas["ana"]
    bia, bia_id = pessoas["bia"]
    ana.post("/amigos", data={"friend_id": bia_id})

    bia.post("/amigos", data={"friend_id": ana_id})

    assert _total_amizades(db) == 1
    assert db.session.scalar(select(Friendship.status)) == "pending"
    assert "Convite recebido" in bia.get("/amigos?q=ana").get_data(as_text=True)
    assert friend_service.list_friends(ana_id) == []
    assert friend_service.list_friends(bia_id) == []


def test_nao_adiciona_a_si_mesmo(pessoas, db):
    ana, ana_id = pessoas["ana"]
    ana.post("/amigos", data={"friend_id": ana_id})
    assert _total_amizades(db) == 0


def test_amigo_inexistente_404(pessoas):
    ana, _ = pessoas["ana"]
    assert ana.post("/amigos", data={"friend_id": 9999}).status_code == 404


def test_amizade_aceita_e_mutua_e_separada(pessoas, db):
    ana, ana_id = pessoas["ana"]
    bia, _ = pessoas["bia"]
    caio, _ = pessoas["caio"]
    _, caio_id = pessoas["caio"]
    friend_service.create_accepted_friendship(ana_id, caio_id)
    db.session.commit()
    assert "Caio Rocha" in ana.get("/amigos").get_data(as_text=True)
    assert "Ana Souza" in caio.get("/amigos").get_data(as_text=True)
    assert "Caio Rocha" not in bia.get("/amigos").get_data(as_text=True)


def test_destinatario_aceita_e_amizade_aparece_para_ambos(pessoas, db):
    ana, ana_id = pessoas["ana"]
    bia, bia_id = pessoas["bia"]
    ana.post("/amigos", data={"friend_id": bia_id})

    resp = bia.post(f"/amigos/convites/{ana_id}/aceitar")

    assert resp.status_code == 302
    assert "Ana Souza" in bia.get("/amigos").get_data(as_text=True)
    assert "Bia Lima" in ana.get("/amigos").get_data(as_text=True)
    assert "Convites recebidos" in bia.get("/amigos").get_data(as_text=True)
    assert _total_amizades(db) == 1
    assert db.session.scalar(select(Friendship.status)) == "accepted"


def test_recusa_remove_pedido_e_permite_novo_convite(pessoas, db):
    ana, ana_id = pessoas["ana"]
    bia, bia_id = pessoas["bia"]
    ana.post("/amigos", data={"friend_id": bia_id})

    resp = bia.post(f"/amigos/convites/{ana_id}/recusar")

    assert resp.status_code == 302
    assert _total_amizades(db) == 0
    assert friend_service.list_friends(ana_id) == []
    assert bia.post(f"/amigos/convites/{ana_id}/aceitar").status_code == 404
    ana.post("/amigos", data={"friend_id": bia_id})
    assert _total_amizades(db) == 1
    assert db.session.scalar(select(Friendship.status)) == "pending"


def test_somente_destinatario_aceita_e_somente_remetente_cancela(pessoas, db):
    ana, ana_id = pessoas["ana"]
    bia, bia_id = pessoas["bia"]
    ana.post("/amigos", data={"friend_id": bia_id})

    assert ana.post(f"/amigos/convites/{bia_id}/aceitar").status_code == 302
    assert bia.post(f"/amigos/convites/{ana_id}/cancelar").status_code == 302
    assert db.session.scalar(select(Friendship.status)) == "pending"
    assert friend_service.list_friends(ana_id) == []


def test_remetente_cancela_e_terceiro_nao_pode_alterar_convite(pessoas, db):
    ana, ana_id = pessoas["ana"]
    bia, bia_id = pessoas["bia"]
    caio, _ = pessoas["caio"]
    ana.post("/amigos", data={"friend_id": bia_id})

    proibido = caio.post(f"/amigos/convites/{ana_id}/aceitar")
    assert proibido.status_code == 404
    assert _total_amizades(db) == 1

    cancelado = ana.post(f"/amigos/convites/{bia_id}/cancelar")
    assert cancelado.status_code == 302
    assert _total_amizades(db) == 0


def test_mask_email():
    assert mask_email("ana.souza@example.com") == "an***@example.com"
    assert mask_email("ab@x.com") == "a***@x.com"
    assert mask_email("sem-arroba") == "***"
