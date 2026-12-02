"""Configuração de exibição: textos, ícones e classes que os templates desenham.

Mesmo padrão do Seminario (dicionário SEASONS lido pelo template): para mudar um rótulo,
ícone ou classe, edite aqui — não no HTML. Regras de negócio NÃO ficam aqui (ver app/services).
Ícones: nomes do Bootstrap Icons (https://icons.getbootstrap.com/), servidos localmente.
"""

# Folhas de estilo, na ordem de carregamento (app/static/css/). Aparência: só tema.css.
CSS_FILES = (
    "tema.css",
    "bootstrap.css",
    "base.css",
    "layout.css",
    "componentes.css",
    "paginas.css",
    "responsivo.css",
)

# Menu lateral. "blueprints": seções que deixam o item ativo (além do próprio endpoint).
MENU = (
    {"endpoint": "main.painel", "rotulo": "Painel", "icone": "bi-grid-1x2", "blueprints": ()},
    {
        "endpoint": "rachas.lista",
        "rotulo": "Rachas",
        "icone": "bi-receipt",
        "blueprints": ("rachas", "items", "settlements"),
    },
    {"endpoint": "friends.index", "rotulo": "Amigos", "icone": "bi-people", "blueprints": ("friends",)},
    {"endpoint": "main.perfil", "rotulo": "Perfil", "icone": "bi-person-circle", "blueprints": ()},
)

# Selo de status do racha. As chaves são os valores gravados no banco.
STATUS_RACHA = {
    "ABERTO": {"rotulo": "Aberto", "icone": "bi-unlock", "classe": "status-aberto"},
    "FECHADO": {"rotulo": "Fechado", "icone": "bi-lock", "classe": "status-fechado"},
}

# Filtros da lista de rachas (?status=). As chaves batem com racha_service.STATUS_FILTROS.
FILTROS_RACHA = (
    {"chave": "todos", "rotulo": "Todos"},
    {"chave": "abertos", "rotulo": "Abertos"},
    {"chave": "fechados", "rotulo": "Fechados"},
)

# Abas do detalhe do racha (?aba=). A primeira é a padrão.
ABAS_RACHA = (
    {"chave": "itens", "rotulo": "Itens", "icone": "bi-bag"},
    {"chave": "saldos", "rotulo": "Saldos", "icone": "bi-wallet2"},
)

# Rótulo do saldo de uma pessoa: a cor nunca é o único sinal (UI04).
ESTADOS_SALDO = {
    "credito": {"rotulo": "recebe", "icone": "bi-arrow-down-left", "classe": "saldo-credit"},
    "debito": {"rotulo": "deve", "icone": "bi-arrow-up-right", "classe": "saldo-debit"},
    "quitado": {"rotulo": "quitado", "icone": "bi-check2", "classe": "saldo-neutral"},
}

# Tons dos cartões de estatística (classe stat-icon-<tom> em componentes.css).
TONS_CARTAO = ("credit", "debit", "neutral", "info")


def status_info(status: str) -> dict:
    return STATUS_RACHA.get(status, STATUS_RACHA["ABERTO"])


def estado_saldo(cents: int) -> dict:
    if cents > 0:
        return ESTADOS_SALDO["credito"]
    if cents < 0:
        return ESTADOS_SALDO["debito"]
    return ESTADOS_SALDO["quitado"]


def stat_card(titulo: str, valor, icone: str, tom: str = "neutral", legenda: str | None = None) -> dict:
    """Monta um cartão de estatística para as rotas (o template só percorre a lista)."""
    if tom not in TONS_CARTAO:
        raise ValueError(f"tom inválido: {tom}")
    return {"titulo": titulo, "valor": valor, "icone": icone, "tom": tom, "legenda": legenda}


def template_context() -> dict:
    return {
        "css_files": CSS_FILES,
        "menu": MENU,
        "filtros_racha": FILTROS_RACHA,
        "abas_racha": ABAS_RACHA,
        "status_info": status_info,
        "estado_saldo": estado_saldo,
    }
