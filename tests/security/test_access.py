"""Acesso por objeto e injeção: SE01, SE02, SE03, SE04."""

import pytest
from sqlalchemy import select

from app.models import Racha
from tests.conftest import criar_racha, tornar_amigos

pytestmark = pytest.mark.security


def test_se01_nao_membro_recebe_404(pessoas):
    ana, _ = pessoas["ana"]
    eva, _ = pessoas["eva"]
    racha_id = criar_racha(ana, "Segredo da Ana")
    for url in (f"/rachas/{racha_id}", f"/rachas/{racha_id}?aba=saldos"):
        resp = eva.get(url)
        assert resp.status_code == 404
        assert "Segredo da Ana" not in resp.get_data(as_text=True)


def test_se01_racha_inexistente_e_alheio_sao_indistinguiveis(pessoas):
    ana, _ = pessoas["ana"]
    eva, _ = pessoas["eva"]
    racha_id = criar_racha(ana)
    alheio = eva.get(f"/rachas/{racha_id}")
    inexistente = eva.get("/rachas/99999")
    assert alheio.status_code == inexistente.status_code == 404
    assert alheio.get_data() == inexistente.get_data()


def test_se01_id_nao_numerico_404(pessoas):
    ana, _ = pessoas["ana"]
    assert ana.get("/rachas/abc").status_code == 404
    assert ana.get("/rachas/-1").status_code == 404


def test_se01_anonimo_nao_ve_rachas_nem_amigos(client):
    for url in ("/rachas", "/rachas/novo", "/rachas/1", "/amigos"):
        resp = client.get(url)
        assert resp.status_code == 302 and "/entrar" in resp.headers["Location"], url


def test_se01_amizade_nao_da_acesso_ao_racha(pessoas):
    ana, _ = pessoas["ana"]
    bia, _ = pessoas["bia"]
    racha_id = criar_racha(ana)
    tornar_amigos(ana, pessoas["bia"][1])
    assert bia.get(f"/rachas/{racha_id}").status_code == 404


def test_se02_dono_vem_da_sessao(pessoas, db):
    eva, eva_id = pessoas["eva"]
    _, ana_id = pessoas["ana"]
    eva.post("/rachas/novo", data={"name": "Meu", "place_name": "", "owner_id": ana_id, "status": "FECHADO"})
    racha = db.session.scalars(select(Racha)).one()
    assert racha.owner_id == eva_id
    assert racha.status == "ABERTO"


@pytest.mark.parametrize("consulta", ["%%%", "___", "' OR 1=1 --", "\\%a"])
def test_se03_busca_trata_curingas_e_sql_como_texto(pessoas, consulta):
    ana, _ = pessoas["ana"]
    resp = ana.get("/amigos", query_string={"q": consulta})
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    for nome in ("Bia Lima", "Caio Rocha", "Eva Martins"):
        assert nome not in html


def test_se04_nome_do_racha_escapado(pessoas):
    ana, _ = pessoas["ana"]
    racha_id = criar_racha(ana, "<img src=x onerror=alert(1)>", '"><script>x</script>')
    for url in (f"/rachas/{racha_id}", "/rachas", "/painel"):
        html = ana.get(url).get_data(as_text=True)
        assert "<img src=x onerror" not in html and "<script>x</script>" not in html, url
