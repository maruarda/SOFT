"""Identidade visual: nome, logo e avatares do site.

PERSONALIZAR: este é o ÚNICO lugar para trocar nome, logo e avatares.
Cores e fontes ficam em app/static/css/tema.css. Passo a passo em docs/guia.md.
O logo (logo.svg) é provisório; os avatares são PNG (avatar_01.png ... avatar_45.png).
"""

# PERSONALIZAR: NOME — aparece no título das abas, no menu e na página inicial.
APP_NAME = "RachaApp"

# PERSONALIZAR: LOGO — caminho dentro de app/static/. Pode ser .svg ou .png.
LOGO_FILE = "img/logo.svg"

# PERSONALIZAR: AVATARES — quantidade de opções no cadastro.
# Se mudar este número, gere uma migração: o banco tem CHECK (avatar_id BETWEEN 1 AND N).
AVATAR_COUNT = 45

# PERSONALIZAR: AVATARES — nome dos arquivos dentro de app/static/ ({:02d} vira 01, 02, ... 45).
AVATAR_FILE_PATTERN = "img/avatars/avatar_{:02d}.png"

# PERSONALIZAR: AVATARES — quais aparecem decorando a página de login/cadastro.
HERO_AVATARS = (14, 11, 40, 41, 37)


def avatar_file(avatar_id: int) -> str:
    """Caminho estático do avatar; IDs fora da faixa caem no avatar 1."""
    if not isinstance(avatar_id, int) or not 1 <= avatar_id <= AVATAR_COUNT:
        avatar_id = 1
    return AVATAR_FILE_PATTERN.format(avatar_id)


def template_context() -> dict:
    return {
        "app_name": APP_NAME,
        "logo_file": LOGO_FILE,
        "avatar_file": avatar_file,
        "avatar_ids": range(1, AVATAR_COUNT + 1),
        "hero_avatars": HERO_AVATARS,
    }
