"""Gera os 25 avatares e o logo PROVISÓRIOS do RachaApp Web, em SVG.

Serão substituídos pela arte final; veja docs/guia.md (seção 4).

Uso (a partir de TF/):  .\\.venv\\Scripts\\python.exe tools\\gerar_avatares.py
Os arquivos são recursos visuais estáticos; as cores aqui não são tokens de interface.
"""

from pathlib import Path

DESTINO = Path(__file__).resolve().parent.parent / "app" / "static" / "img"

FUNDOS = ["#E6E8F3", "#FCEDE5", "#DFF3EE", "#EFE3F8", "#E1EEFB"]
PELES = ["#F6D5BE", "#E8B48F", "#C98B62", "#9C6644", "#6F4A32"]
CABELOS = ["#2B2A33", "#5B3A29", "#A0522D", "#D9A441", "#8C8FA6"]
CAMISAS = ["#454E78", "#F2A27E", "#18794E", "#9B6BC8", "#3D7CC9"]


def cabelo(estilo: int, cor: str) -> str:
    formas = [
        # curto
        f'<path d="M30 44c0-14 9-22 20-22s20 8 20 22c-4-6-10-9-20-9s-16 3-20 9z" fill="{cor}"/>',
        # longo
        f'<path d="M27 46c0-16 10-25 23-25s23 9 23 25v22h-8V45c-4-5-9-7-15-7s-11 2-15 7v23h-8z" fill="{cor}"/>',
        # coque
        f'<circle cx="50" cy="18" r="8" fill="{cor}"/><path d="M30 44c0-14 9-22 20-22s20 8 20 22c-5-7-11-10-20-10s-15 3-20 10z" fill="{cor}"/>',
        # cacheado
        "".join(f'<circle cx="{x}" cy="{y}" r="7" fill="{cor}"/>' for x, y in
                [(32, 36), (38, 27), (47, 23), (56, 24), (64, 30), (68, 39), (30, 45), (70, 47)]),
        # boné
        f'<path d="M29 40c1-12 10-19 21-19s20 7 21 19z" fill="{cor}"/><rect x="48" y="37" width="28" height="5" rx="2.5" fill="{cor}"/>',
    ]
    return formas[estilo]


def avatar(n: int) -> str:
    i = n - 1
    fundo = FUNDOS[i % 5]
    pele = PELES[(i * 3 + i // 5) % 5]
    cor_cabelo = CABELOS[(i * 2 + 1) % 5]
    camisa = CAMISAS[(i + i // 5) % 5]
    estilo = (i // 5 + i) % 5
    oculos = n % 6 == 0
    extra = (
        '<g fill="none" stroke="#1E2135" stroke-width="2"><circle cx="43" cy="47" r="5"/>'
        '<circle cx="57" cy="47" r="5"/><path d="M48 47h4"/></g>'
        if oculos else ""
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img">
<circle cx="50" cy="50" r="50" fill="{fundo}"/>
<clipPath id="c{n}"><circle cx="50" cy="50" r="50"/></clipPath>
<g clip-path="url(#c{n})">
<path d="M18 100c2-18 15-28 32-28s30 10 32 28z" fill="{camisa}"/>
<rect x="44" y="60" width="12" height="14" rx="5" fill="{pele}"/>
<ellipse cx="50" cy="48" rx="19" ry="21" fill="{pele}"/>
{cabelo(estilo, cor_cabelo)}
<circle cx="43" cy="48" r="2.4" fill="#1E2135"/><circle cx="57" cy="48" r="2.4" fill="#1E2135"/>
<path d="M43 57q7 6 14 0" fill="none" stroke="#1E2135" stroke-width="2.4" stroke-linecap="round"/>
{extra}
</g>
</svg>
"""


LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="RachaApp">
<rect width="64" height="64" rx="16" fill="#454E78"/>
<circle cx="32" cy="32" r="18" fill="#FFFFFF"/>
<path d="M32 32V14a18 18 0 0 1 15.6 27z" fill="#F2A27E"/>
<path d="M32 32l15.6 9A18 18 0 0 1 16.4 41z" fill="#DFF3EE"/>
<path d="M32 14v18M32 32l15.6 9M32 32l-15.6 9" stroke="#454E78" stroke-width="3" stroke-linecap="round"/>
</svg>
"""


def main() -> None:
    pasta = DESTINO / "avatars"
    pasta.mkdir(parents=True, exist_ok=True)
    for n in range(1, 26):
        (pasta / f"avatar_{n:02d}.svg").write_text(avatar(n), encoding="utf-8")
    (DESTINO / "logo.svg").write_text(LOGO, encoding="utf-8")
    print(f"25 avatares e logo gerados em {DESTINO}")


if __name__ == "__main__":
    main()
