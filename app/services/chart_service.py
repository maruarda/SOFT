"""Gráficos gerados no servidor com Matplotlib (padrão do /chart/ do Seminario).

As cores NÃO ficam aqui: são lidas de app/static/css/tema.css, para que trocar a paleta
no tema também mude os gráficos. Usa matplotlib.figure.Figure (sem pyplot): seguro entre requisições.
"""

import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from .money import format_brl

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
TEMA_CSS = STATIC_DIR / "css" / "tema.css"

_TOKEN = re.compile(r"--([a-z0-9-]+)\s*:\s*(#[0-9A-Fa-f]{6})\b")


@lru_cache(maxsize=1)
def tema_cores() -> dict[str, str]:
    """{nome_do_token: '#RRGGBB'} lidos do tema (ex.: 'credit', 'debit', 'text')."""
    return dict(_TOKEN.findall(TEMA_CSS.read_text(encoding="utf-8")))


def resumo_png(a_receber_cents: int, a_pagar_cents: int) -> bytes:
    """Barras horizontais "A receber" × "A pagar" com os valores escritos ao lado."""
    from matplotlib.figure import Figure  # import tardio: o Matplotlib é pesado

    cores = tema_cores()
    texto = cores.get("text", "#000000")
    fundo = cores.get("surface", "#FFFFFF")

    fig = Figure(figsize=(4.2, 1.9), dpi=144, facecolor=fundo)
    ax = fig.add_subplot()
    ax.set_facecolor(fundo)
    rotulos = ["A pagar", "A receber"]
    valores = [a_pagar_cents / 100, a_receber_cents / 100]
    barras = ax.barh(rotulos, valores, color=[cores.get("debit", "#000000"), cores.get("credit", "#000000")],
                     height=0.55)
    maior = max(valores) or 1
    ax.set_xlim(0, maior * 1.45)
    for barra, centavos in zip(barras, (a_pagar_cents, a_receber_cents), strict=True):
        ax.text(barra.get_width() + maior * 0.03, barra.get_y() + barra.get_height() / 2, format_brl(centavos),
                va="center", ha="left", color=texto, fontsize=10, fontweight="bold")
    ax.tick_params(axis="y", colors=texto, length=0, labelsize=10)
    ax.set_xticks([])
    for lado in ax.spines.values():
        lado.set_visible(False)
    fig.tight_layout(pad=0.4)

    saida = BytesIO()
    fig.savefig(saida, format="png", facecolor=fundo)
    return saida.getvalue()
