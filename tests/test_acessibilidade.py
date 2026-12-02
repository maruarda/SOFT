"""Verificações automáticas de acessibilidade no HTML (UI01–UI07, parte automatizável do passo 5.10).

A conferência visual (360/1024/1440px, navegação por teclado) continua manual.
"""

import re
from html.parser import HTMLParser

import pytest
from sqlalchemy import select

from app.branding import AVATAR_COUNT
from app.models import Item
from tests.conftest import confirmar, criar_racha, lancar_item, tornar_amigos


class Coletor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.h1 = 0
        self.titulo = ""
        self._no_titulo = False
        self.html_lang = None
        self.imgs_sem_alt = []
        self.campos = []  # (id, tipo, tem_aria_label)
        self.labels_for = set()
        self.forms_post_sem_csrf = 0
        self._form_post = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.html_lang = a.get("lang")
        elif tag == "h1":
            self.h1 += 1
        elif tag == "title":
            self._no_titulo = True
        elif tag == "img" and "alt" not in a:
            self.imgs_sem_alt.append(a.get("src"))
        elif tag == "label" and a.get("for"):
            self.labels_for.add(a["for"])
        elif tag in ("input", "select", "textarea"):
            tipo = a.get("type", tag)
            if tipo not in ("hidden", "submit", "button"):
                self.campos.append((a.get("id"), tipo, "aria-label" in a))
            if self._form_post is not None and a.get("name") == "csrf_token":
                self._form_post = True
        elif tag == "form" and a.get("method", "get").lower() == "post":
            self._form_post = False

    def handle_endtag(self, tag):
        if tag == "title":
            self._no_titulo = False
        elif tag == "form" and self._form_post is not None:
            if self._form_post is False:
                self.forms_post_sem_csrf += 1
            self._form_post = None

    def handle_data(self, data):
        if self._no_titulo:
            self.titulo += data


def _analisar(html):
    coletor = Coletor()
    coletor.feed(html)
    return coletor


@pytest.fixture()
def paginas(pessoas, db, app):
    """Cria um cenário completo e devolve (cliente da Ana, lista de URLs autenticadas)."""
    ana, ana_id = pessoas["ana"]
    _, bia_id = pessoas["bia"]
    tornar_amigos(ana, bia_id)
    racha_id = criar_racha(ana, "Praia")
    lancar_item(ana, racha_id, "Gelo", "10", ana_id, [ana_id, bia_id])
    item_id = db.session.scalars(select(Item.id)).one()
    db.session.rollback()
    outro = criar_racha(ana, "Pago")
    lancar_item(ana, outro, "Pão", "10", ana_id, [ana_id, bia_id])
    confirmar(ana, outro, bia_id)
    app.config["WTF_CSRF_ENABLED"] = True  # só para ler as páginas e conferir o token nos formulários
    urls = [
        "/painel", "/perfil", "/amigos", "/amigos?q=bia", "/rachas", "/rachas?status=fechados", "/rachas/novo",
        f"/rachas/{racha_id}", f"/rachas/{racha_id}?aba=saldos", f"/rachas/{racha_id}/itens/novo",
        f"/rachas/{racha_id}/itens/{item_id}/editar", f"/rachas/{racha_id}/itens/{item_id}/excluir",
        f"/rachas/{racha_id}/membros/{bia_id}", f"/rachas/{racha_id}/fechar", f"/rachas/{racha_id}/excluir",
        "/rachas/99999",
    ]
    return ana, urls


def _conferir(html, url):
    c = _analisar(html)
    assert c.html_lang == "pt-BR", url
    assert c.h1 == 1, f"{url}: {c.h1} h1"
    assert c.titulo.strip().endswith("RachaApp"), url
    assert not c.imgs_sem_alt, f"{url}: {c.imgs_sem_alt}"
    for campo_id, tipo, aria in c.campos:
        assert aria or (campo_id and campo_id in c.labels_for), f"{url}: campo {campo_id} ({tipo}) sem rótulo"
    assert c.forms_post_sem_csrf == 0, f"{url}: formulário POST sem CSRF"
    assert 'href="#conteudo"' in html and 'id="conteudo"' in html, url
    return c.titulo.strip()


def test_paginas_autenticadas(paginas):
    ana, urls = paginas
    titulos = {}
    for url in urls:
        resp = ana.get(url)
        assert resp.status_code in (200, 404), url
        titulos[url] = _conferir(resp.get_data(as_text=True), url)
    principais = [titulos[u] for u in ("/painel", "/perfil", "/amigos", "/rachas", "/rachas/novo")]
    assert len(set(principais)) == len(principais)


@pytest.mark.parametrize("url", ["/", "/entrar", "/cadastro", "/nao-existe"])
def test_paginas_publicas(app, client, url):
    app.config["WTF_CSRF_ENABLED"] = True
    resp = client.get(url)
    _conferir(resp.get_data(as_text=True), url)


def test_seletor_de_avatar_e_um_grupo_de_radios(client):
    html = client.get("/cadastro").get_data(as_text=True)
    assert re.search(r"<fieldset[^>]*avatar-picker", html) and "<legend" in html
    assert html.count('type="radio"') == AVATAR_COUNT
