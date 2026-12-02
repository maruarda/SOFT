"""Testes unitários das funções puras de segurança e privacidade.

Críticas porque protegem contra redirecionamento aberto (safe_next_url), exposição de e-mail
(mask_email), localização precisa demais (parse_coords) e contas duplicadas (normalize_email).
"""

import pytest

from app.branding import AVATAR_COUNT, avatar_file
from app.services.auth_service import normalize_email, normalize_name, safe_next_url
from app.services.friend_service import mask_email
from app.services.racha_service import CoordenadaError, parse_coords


@pytest.mark.parametrize("destino", ["/painel", "/rachas/1?aba=saldos"])
def test_next_interno_aceito(destino):
    assert safe_next_url(destino) == destino


@pytest.mark.parametrize(
    "destino",
    [None, "", "https://malicioso.example", "//malicioso.example", "/\\malicioso.example", "painel",
     "javascript:alert(1)"],
)
def test_next_externo_recusado(destino):
    assert safe_next_url(destino) is None


def test_email_normalizado():
    assert normalize_email("  ANA@Example.COM ") == "ana@example.com"
    assert normalize_email(None) == ""


def test_nome_normalizado():
    assert normalize_name("  Ana   Souza ") == "Ana Souza"


@pytest.mark.parametrize(
    ("email", "mascarado"),
    [("ana.souza@example.com", "an***@example.com"), ("ab@example.com", "a***@example.com"), ("sem-arroba", "***")],
)
def test_mascara_de_email(email, mascarado):
    assert mask_email(email) == mascarado


def test_coordenadas_vazias_sao_opcionais():
    assert parse_coords("", "  ") == (None, None)


def test_coordenadas_arredondadas_a_tres_casas():
    assert parse_coords("-15.79412", "-47.88267") == (-15.794, -47.883)


@pytest.mark.parametrize(("lat", "lng"), [("abc", "1"), ("91", "0"), ("0", "181"), ("10", ""), ("nan", "0")])
def test_coordenadas_invalidas(lat, lng):
    with pytest.raises(CoordenadaError):
        parse_coords(lat, lng)


def test_avatar_fora_da_faixa_cai_no_primeiro():
    assert avatar_file(0) == avatar_file(1)
    assert avatar_file(AVATAR_COUNT + 1) == avatar_file(1)
    assert avatar_file("3") == avatar_file(1)
    assert avatar_file(AVATAR_COUNT).endswith(f"{AVATAR_COUNT:02d}.png")
