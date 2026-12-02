"""Etapa 6: localização opcional (RA02) e gráfico gerado no servidor."""

import pytest
from sqlalchemy import select

from app.models import Racha
from app.services import chart_service
from app.services.racha_service import CoordenadaError, parse_coords
from tests.conftest import criar_racha, lancar_item, tornar_amigos

# ---------- Localização ----------


@pytest.mark.parametrize(
    ("lat", "lng", "esperado"),
    [
        ("", "", (None, None)),
        (None, None, (None, None)),
        ("-30.03456", "-51.21789", (-30.035, -51.218)),
        ("90", "-180", (90.0, -180.0)),
    ],
)
def test_parse_coords_validas(lat, lng, esperado):
    assert parse_coords(lat, lng) == esperado


@pytest.mark.parametrize(
    ("lat", "lng"), [("10", ""), ("", "10"), ("91", "0"), ("0", "181"), ("abc", "1"), ("nan", "1")]
)
def test_parse_coords_invalidas(lat, lng):
    with pytest.raises(CoordenadaError):
        parse_coords(lat, lng)


def test_criar_sem_localizacao_continua_funcionando(pessoas, db):
    ana, _ = pessoas["ana"]
    racha_id = criar_racha(ana, "Sem mapa", "")
    racha = db.session.get(Racha, racha_id)
    assert racha.latitude is None and racha.longitude is None
    assert "ver no mapa" not in ana.get(f"/rachas/{racha_id}").get_data(as_text=True)


def test_criar_com_localizacao_arredonda_e_mostra_link(pessoas, db):
    ana, _ = pessoas["ana"]
    resp = ana.post("/rachas/novo", data={"name": "Praia", "place_name": "Pinhal",
                                          "latitude": "-30.249871", "longitude": "-50.234567"})
    assert resp.status_code == 302
    racha = db.session.scalars(select(Racha)).one()
    assert (racha.latitude, racha.longitude) == (-30.25, -50.235)
    html = ana.get(f"/rachas/{racha.id}").get_data(as_text=True)
    assert "ver no mapa" in html and "openstreetmap.org/?mlat=-30.25&amp;mlon=-50.235" in html
    assert 'rel="noopener noreferrer"' in html


def test_localizacao_invalida_nao_grava(pessoas, db):
    ana, _ = pessoas["ana"]
    resp = ana.post("/rachas/novo", data={"name": "Praia", "latitude": "200", "longitude": "0"})
    assert resp.status_code == 200 and "fora do intervalo" in resp.get_data(as_text=True)
    assert db.session.scalars(select(Racha)).all() == []


def test_formulario_tem_botao_e_script_de_localizacao(pessoas):
    ana, _ = pessoas["ana"]
    html = ana.get("/rachas/novo").get_data(as_text=True)
    assert 'id="usar-localizacao"' in html and "/static/js/geo.js" in html
    assert 'name="latitude"' in html and 'name="longitude"' in html


# ---------- Gráfico ----------


def test_cores_do_grafico_vem_do_tema():
    cores = chart_service.tema_cores()
    for token in ("credit", "debit", "text", "surface"):
        assert cores[token].startswith("#") and len(cores[token]) == 7


def test_png_valido():
    png = chart_service.resumo_png(6666, 1500)
    assert png.startswith(b"\x89PNG\r\n\x1a\n") and len(png) > 1000


def test_rota_do_grafico(pessoas):
    ana, ana_id = pessoas["ana"]
    _, bia_id = pessoas["bia"]
    tornar_amigos(ana, bia_id)
    racha_id = criar_racha(ana)
    lancar_item(ana, racha_id, "Carne", "100,00", ana_id, [ana_id, bia_id])
    resp = ana.get("/graficos/resumo.png")
    assert resp.status_code == 200 and resp.mimetype == "image/png"
    assert "no-store" in resp.headers["Cache-Control"]
    painel = ana.get("/painel").get_data(as_text=True)
    assert "/graficos/resumo.png" in painel
    assert "a receber R$ 50,00; a pagar R$ 0,00" in painel


def test_painel_sem_valores_nao_mostra_grafico(pessoas):
    eva, _ = pessoas["eva"]
    html = eva.get("/painel").get_data(as_text=True)
    assert "/graficos/resumo.png" not in html and "Tudo em dia" in html


def test_grafico_exige_login(client):
    assert client.get("/graficos/resumo.png").status_code == 302
