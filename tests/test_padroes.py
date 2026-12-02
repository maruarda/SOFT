"""Etapa 2B: CSS separado por partes e templates dinâmicos guiados por app/ui_config.py."""

import re
from pathlib import Path

import pytest

from app import ui_config
from app.models import ABERTO, FECHADO
from app.services.racha_service import STATUS_FILTROS
from tests.conftest import criar_racha

APP_DIR = Path(__file__).resolve().parents[1] / "app"
CSS_DIR = APP_DIR / "static" / "css"
COR_LITERAL = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(\s*\d|\bhsla?\(\s*\d")


# ---------- CSS por partes ----------

def test_css_files_existem_e_nao_ha_sobras():
    existentes = {p.name for p in CSS_DIR.glob("*.css")}
    assert existentes == set(ui_config.CSS_FILES)
    assert ui_config.CSS_FILES[0] == "tema.css"


def test_so_tema_css_tem_cores_literais():
    for arquivo in CSS_DIR.glob("*.css"):
        texto = arquivo.read_text(encoding="utf-8")
        tem_cor = bool(COR_LITERAL.search(texto))
        assert tem_cor == (arquivo.name == "tema.css"), arquivo.name


def test_fontes_declaradas_so_no_tema():
    for arquivo in CSS_DIR.glob("*.css"):
        if arquivo.name != "tema.css":
            assert "@font-face" not in arquivo.read_text(encoding="utf-8"), arquivo.name


def test_templates_sem_cor_nem_estilo_inline():
    for arquivo in (APP_DIR / "templates").rglob("*.html"):
        texto = arquivo.read_text(encoding="utf-8")
        assert " style=" not in texto, arquivo
        assert not COR_LITERAL.search(texto), arquivo


def test_paginas_carregam_css_na_ordem(client):
    html = client.get("/").get_data(as_text=True)
    posicoes = [html.index(f"/static/css/{nome}") for nome in ui_config.CSS_FILES]
    assert posicoes == sorted(posicoes)


# ---------- Configuração de exibição coerente com as regras ----------

def test_status_cobrem_os_valores_do_banco():
    assert set(ui_config.STATUS_RACHA) == {ABERTO, FECHADO}


def test_filtros_batem_com_o_servico():
    assert {f["chave"] for f in ui_config.FILTROS_RACHA} == set(STATUS_FILTROS)


def test_menu_aponta_para_rotas_existentes(app):
    endpoints = set(app.view_functions)
    for item in ui_config.MENU:
        assert item["endpoint"] in endpoints


@pytest.mark.parametrize(("cents", "rotulo"), [(100, "recebe"), (-1, "deve"), (0, "quitado")])
def test_estado_saldo(cents, rotulo):
    assert ui_config.estado_saldo(cents)["rotulo"] == rotulo


def test_stat_card_rejeita_tom_desconhecido():
    with pytest.raises(ValueError):
        ui_config.stat_card("X", 1, "bi-x", tom="roxo")


# ---------- Mudar o dicionário muda a página (checkpoint C2B) ----------

def test_rotulo_vem_do_ui_config(pessoas, monkeypatch):
    ana, _ = pessoas["ana"]
    criar_racha(ana, "Praia")
    monkeypatch.setitem(ui_config.STATUS_RACHA, ABERTO, {**ui_config.STATUS_RACHA[ABERTO], "rotulo": "Em andamento"})
    monkeypatch.setattr(ui_config, "MENU", ({**ui_config.MENU[0], "rotulo": "Início"}, *ui_config.MENU[1:]))
    html = ana.get("/rachas").get_data(as_text=True)
    assert "Em andamento" in html
    assert "Início" in html


def test_painel_desenha_cartoes_da_rota(pessoas):
    ana, _ = pessoas["ana"]
    criar_racha(ana)
    html = ana.get("/painel").get_data(as_text=True)
    assert html.count('class="stat-card"') == 4
    for titulo in ("A receber", "A pagar", "Rachas abertos", "Amigos"):
        assert titulo in html


def test_filtro_marca_opcao_escolhida(pessoas):
    ana, _ = pessoas["ana"]
    html = ana.get("/rachas?status=fechados").get_data(as_text=True)
    ativo = re.search(r'<a class="nav-link active"[^>]*>([^<]+)</a>', html)
    assert ativo and ativo.group(1).strip() == "Fechados"


def test_aba_marcada_e_padrao(pessoas):
    ana, _ = pessoas["ana"]
    racha_id = criar_racha(ana)
    for url, esperada in ((f"/rachas/{racha_id}", "Itens"), (f"/rachas/{racha_id}?aba=saldos", "Saldos"),
                          (f"/rachas/{racha_id}?aba=xyz", "Itens")):
        html = ana.get(url).get_data(as_text=True)
        ativa = re.search(r'<a class="nav-link active"[^>]*>\s*<i[^>]*></i>\s*([^<]+?)\s*</a>', html)
        assert ativa and ativa.group(1) == esperada, url
