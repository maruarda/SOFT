from app.branding import AVATAR_COUNT, avatar_file


def test_inicio_publico(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Bem-vindo ao RachaApp" in resp.get_data(as_text=True)


def test_estaticos_locais(client):
    from app.ui_config import CSS_FILES

    for arquivo in CSS_FILES:
        assert client.get(f"/static/css/{arquivo}").status_code == 200, arquivo
    for caminho in (
        "/static/vendor/bootstrap/bootstrap.min.css",
        "/static/img/logo.svg",
        f"/static/{avatar_file(1)}",
        f"/static/{avatar_file(AVATAR_COUNT)}",
    ):
        assert client.get(caminho).status_code == 200, caminho


def test_pagina_404_generica(client):
    resp = client.get("/nao-existe")
    assert resp.status_code == 404
    assert "Página não encontrada" in resp.get_data(as_text=True)
