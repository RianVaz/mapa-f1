"""Gera a página 2 (o mapa temático) em A4 paisagem: entrega/pagina2_mapa.pdf e .png.

Entradas (geradas por scripts/carregar_postgis.py a partir das views do PostGIS):
    dados/tratados/mapa_f1.gpkg        camadas circuito_gp e pais_gp
    dados/tratados/estatisticas.json   números do quadro de destaques e do gráfico
    grupo.txt                          nomes do grupo (um por linha), para os créditos

Simbologia (ver o Diagrama de Apresentação em docs/modelagem_omtg.md):
    círculos com ÁREA proporcional ao número de GPs do circuito (mesma escala no
    mapa-múndi e no destaque da Europa), cor pela década de estreia (rampa
    sequencial), contorno escuro nos circuitos do calendário de 2026.

Uso (a partir da raiz do repositório):
    python scripts/gerar_mapa.py
"""
import json
from datetime import date
from pathlib import Path

import geopandas as gpd
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle
from pyproj import Transformer
from shapely.geometry import box

import estilo as E

TRATADOS = Path("dados/tratados")
ENTREGA = Path("entrega")
CRS_MUNDO = "EPSG:8857"    # Equal Earth (áreas iguais)
CRS_EUROPA = "EPSG:3035"   # ETRS89 / LAEA Europe

LARGURA_MM, ALTURA_MM = 297, 210
D_MAX_MM = 9.0             # diâmetro do maior círculo (76 GPs)
MM = 1 / 25.4              # mm -> polegadas
PT_POR_MM = 72 / 25.4

ESTREITA, TEXTO = E.configurar_fontes()
HALO = [pe.withStroke(linewidth=2.2, foreground="white")]


# ---------------------------------------------------------------------------
# utilitários
# ---------------------------------------------------------------------------
def eixo_mm(fig, x, y, w, h, **kw):
    """Cria um eixo posicionado em milímetros (origem no canto superior esquerdo)."""
    return fig.add_axes([x / LARGURA_MM, 1 - (y + h) / ALTURA_MM,
                         w / LARGURA_MM, h / ALTURA_MM], **kw)


def texto_mm(fig, x, y, s, **kw):
    return fig.text(x / LARGURA_MM, 1 - y / ALTURA_MM, s, **kw)


def tamanho_pt2(n_gps, max_gps):
    """Área do marcador (pt²) proporcional ao número de GPs."""
    d_pt = D_MAX_MM * PT_POR_MM * np.sqrt(np.asarray(n_gps) / max_gps)
    return d_pt ** 2


def linhas_graticula(crs, passo=30, n=200):
    t = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    linhas = []
    for lon in range(-180, 181, passo):
        lat = np.linspace(-90, 90, n)
        linhas.append(t.transform(np.full(n, lon), lat))
    for lat in range(-60, 61, passo):
        lon = np.linspace(-180, 180, n)
        linhas.append(t.transform(lon, np.full(n, lat)))
    return linhas


def contorno_mundo(crs, n=400):
    t = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    lat = np.linspace(-90, 90, n)
    x1, y1 = t.transform(np.full(n, -180.0), lat)
    x2, y2 = t.transform(np.full(n, 180.0), lat[::-1])
    return np.column_stack([np.r_[x1, x2], np.r_[y1, y2]])


def desenhar_circulos(ax, circ, max_gps):
    circ = circ.sort_values("n_gps", ascending=False)       # grandes embaixo
    for ativo, borda, lw in [(False, "white", 0.45), (True, E.PRETO, 0.75)]:
        sub = circ[circ["ativo"] == ativo]
        ax.scatter(sub.geometry.x, sub.geometry.y, s=tamanho_pt2(sub["n_gps"], max_gps),
                   c=[E.COR_DECADA[d] for d in sub["decada"]], edgecolors=borda,
                   linewidths=lw, alpha=0.92, zorder=5 if not ativo else 6)


def rotular(ax, circ, rotulos, max_gps, tamanho=6.4):
    """Rótulo "Nome nº de GPs" deslocado (dx, dy) pontos; com linha de chamada
    (saindo da borda do círculo) quando o 5º item da tupla for True."""
    for cid, (texto, dx, dy, ha, *chamada) in rotulos.items():
        linha = circ[circ["circuit_id"] == cid]
        if linha.empty:
            continue
        r = linha.iloc[0]
        raio_pt = np.sqrt(tamanho_pt2(r["n_gps"], max_gps)) / 2
        seta = (dict(arrowstyle="-", color=E.PRETO, linewidth=0.45, shrinkA=1.5,
                     shrinkB=raio_pt) if chamada and chamada[0] else None)
        ax.annotate(f"{texto} {r['n_gps']}", (r.geometry.x, r.geometry.y),
                    xytext=(dx, dy), textcoords="offset points", ha=ha, va="center",
                    fontsize=tamanho, fontfamily=ESTREITA, color=E.PRETO,
                    path_effects=HALO, arrowprops=seta, zorder=10)


# ---------------------------------------------------------------------------
# dados
# ---------------------------------------------------------------------------
circ = gpd.read_file(TRATADOS / "mapa_f1.gpkg", layer="circuito_gp")
paises = gpd.read_file(TRATADOS / "mapa_f1.gpkg", layer="pais_gp")
paises = paises[paises["continente"] != "Antarctica"]
est = json.loads((TRATADOS / "estatisticas.json").read_text(encoding="utf-8"))
grupo_txt = Path("grupo.txt")
grupo = [n.strip() for n in grupo_txt.read_text(encoding="utf-8").splitlines()
         if n.strip() and not n.startswith("#")] if grupo_txt.exists() else []
MAX_GPS = int(circ["n_gps"].max())

resumo = est["resumo"][0]
europa = est["europa"][0]
data_coleta = date.fromisoformat(resumo["data_coleta"]).strftime("%d/%m/%Y")
novos_2000 = est["novos_desde_2000"]
n_novos = len(novos_2000)
n_novos_fora = sum(not r["europa"] for r in novos_2000)

# ---------------------------------------------------------------------------
# página
# ---------------------------------------------------------------------------
fig = plt.figure(figsize=(LARGURA_MM * MM, ALTURA_MM * MM), facecolor="white")

# Cabeçalho
fig.add_artist(Rectangle((10 / LARGURA_MM, 1 - 25 / ALTURA_MM), 1.6 / LARGURA_MM,
                         16 / ALTURA_MM, transform=fig.transFigure, color=E.VERMELHO))
texto_mm(fig, 14, 12.2, "FÓRMULA 1 · CAMPEONATO MUNDIAL · 1950–2026", fontsize=8.5,
         fontfamily=ESTREITA, fontweight="bold", color=E.VERMELHO, va="baseline")
texto_mm(fig, 13.4, 22.6, "Da Europa para o mundo", fontsize=25, fontfamily=ESTREITA,
         fontweight="bold", color=E.PRETO, va="baseline")
texto_mm(fig, 110, 17.2,
         f"Os {resumo['circuitos']} circuitos que já receberam um GP do Mundial de F1 "
         f"({resumo['gps']:,} corridas em {resumo['temporadas']} temporadas).".replace(",", "."),
         fontsize=9, color=E.CINZA_TEXTO, va="baseline")
texto_mm(fig, 110, 22.0,
         "O tamanho do círculo mostra quantos GPs o circuito recebeu; a cor, a década da estreia.",
         fontsize=9, color=E.CINZA_TEXTO, va="baseline")

# ---------------------------------------------------------------------------
# Mapa-múndi (Equal Earth)
# ---------------------------------------------------------------------------
t_mundo = Transformer.from_crs("EPSG:4326", CRS_MUNDO, always_xy=True)
_, y_min = t_mundo.transform(0, -57)
_, y_max = t_mundo.transform(0, 79)
x_lim = t_mundo.transform(180, 0)[0]
mx, my, mw = 10, 29, 190
mh = mw * (y_max - y_min) / (2 * x_lim)
ax = eixo_mm(fig, mx, my, mw, mh)
ax.set_xlim(-x_lim, x_lim)
ax.set_ylim(y_min, y_max)
ax.set_axis_off()

ax.add_patch(Polygon(contorno_mundo(CRS_MUNDO), closed=True, facecolor=E.OCEANO,
                     edgecolor="#c9d0d8", linewidth=0.6, zorder=0))
for xs, ys in linhas_graticula(CRS_MUNDO):
    ax.plot(xs, ys, color=E.GRATICULA, linewidth=0.35, zorder=1)
p_mundo = paises.to_crs(CRS_MUNDO)
p_mundo[~p_mundo["recebeu_gp"]].plot(ax=ax, color=E.TERRA, edgecolor=E.CONTORNO,
                                     linewidth=0.25, zorder=2)
p_mundo[p_mundo["recebeu_gp"]].plot(ax=ax, color=E.TERRA_GP, edgecolor=E.CONTORNO,
                                    linewidth=0.25, zorder=2)
c_mundo = circ.to_crs(CRS_MUNDO)
desenhar_circulos(ax, c_mundo, MAX_GPS)

ROTULOS_MUNDO = {
    "villeneuve": ("Montreal", 7, 4, "left"),
    "watkins_glen": ("Watkins Glen", 6, -5, "left"),
    "indianapolis": ("Indianápolis", -6, 4, "right"),
    "americas": ("Austin", -6, -1, "right"),
    "vegas": ("Las Vegas", -5, 3, "right"),
    "miami": ("Miami", 4, -5, "left"),
    "rodriguez": ("Cidade do México", -7, -3, "right"),
    "interlagos": ("Interlagos", -8, -1, "right"),
    "jacarepagua": ("Jacarepaguá", 6, 2, "left"),
    "galvez": ("Buenos Aires", -7, -2, "right"),
    "kyalami": ("Kyalami", 7, 0, "left"),
    "bahrain": ("Bahrein", -6, 5, "right"),
    "yas_marina": ("Abu Dhabi", 6, -4, "left"),
    "jeddah": ("Jeddah", -5, -4, "right"),
    "baku": ("Baku", 5, 3, "left"),
    "shanghai": ("Xangai", -7, 3, "right"),
    "suzuka": ("Suzuka", 8, -1, "left"),
    "sepang": ("Sepang", -7, 1, "right"),
    "marina_bay": ("Singapura", 6, -5, "left"),
    "albert_park": ("Melbourne", 7, -2, "left"),
}
rotular(ax, c_mundo, ROTULOS_MUNDO, MAX_GPS)

# ---------------------------------------------------------------------------
# Destaque da Europa (ETRS89-LAEA), mesma escala de símbolos
# ---------------------------------------------------------------------------
t_eur = Transformer.from_crs("EPSG:4326", CRS_EUROPA, always_xy=True)
ex, ey, ew, eh = 205, 29, 82, 112
# enquadramento: circuitos da Europa Ocidental e Central (Portugal à Hungria) + margem
c_oeste = circ[circ["europa"] & (circ["lon"] < 25)].to_crs(CRS_EUROPA)
x0, y0, x1, y1 = c_oeste.total_bounds
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
meia_l = max((x1 - x0) / 2, (y1 - y0) / 2 * ew / eh) * 1.12
meia_a = meia_l * eh / ew
ext = (cx - meia_l, cx + meia_l, cy - meia_a, cy + meia_a)
axe = eixo_mm(fig, ex, ey, ew, eh)
axe.set_xlim(ext[0], ext[1])
axe.set_ylim(ext[2], ext[3])
axe.set_xticks([])
axe.set_yticks([])
axe.set_facecolor(E.OCEANO)
for s in axe.spines.values():
    s.set_edgecolor(E.PRETO)
    s.set_linewidth(0.8)

recorte = box(-40, 20, 60, 75)
p_eur = gpd.clip(paises, recorte).to_crs(CRS_EUROPA)
p_eur[~p_eur["recebeu_gp"]].plot(ax=axe, color=E.TERRA, edgecolor=E.CONTORNO, linewidth=0.4)
p_eur[p_eur["recebeu_gp"]].plot(ax=axe, color=E.TERRA_GP, edgecolor=E.CONTORNO, linewidth=0.4)
c_eur = circ.to_crs(CRS_EUROPA)
desenhar_circulos(axe, c_eur, MAX_GPS)
axe.set_xlabel("")
axe.set_ylabel("")
ROTULOS_EUROPA = {        # deslocamentos em pontos, planejados para este enquadramento
    "monza": ("Monza", 15.9, -1.4, "left"),
    "monaco": ("Mônaco", 0, -17.6, "center"),
    "imola": ("Imola", 0, -13.3, "center"),
    "silverstone": ("Silverstone", -13.9, 0, "right"),
    "zandvoort": ("Zandvoort", 0, 13.9, "center"),
    "spa": ("Spa", -26.4, 0, "right", True),
    "nurburgring": ("Nürburgring", 24, 13.9, "left", True),
    "hockenheimring": ("Hockenheim", 10.2, -1.7, "left"),
    "hungaroring": ("Hungaroring", 11, 31.5, "right", True),
    "red_bull_ring": ("Red Bull Ring", 40, -30.3, "right", True),
    "catalunya": ("Barcelona", 0, -13.9, "center"),
    "madring": ("Madring (2026)", -4, 9, "right"),
}
rotular(axe, c_eur, ROTULOS_EUROPA, MAX_GPS, tamanho=6.2)
texto_mm(fig, ex + 2.2, ey + 4.6, "DESTAQUE: EUROPA", fontsize=7.5, fontfamily=ESTREITA,
         fontweight="bold", color=E.PRETO, path_effects=HALO)
texto_mm(fig, ex + 2.2, ey + 8.4,
         f"{europa['circuitos_europa']} dos {europa['circuitos_total']} circuitos",
         fontsize=6.5, color=E.CINZA_TEXTO, path_effects=HALO)

# barra de escala (só no destaque: no mapa-múndi a escala varia)
bx, by = ext[0] + 0.07 * (ext[1] - ext[0]), ext[2] + 0.045 * (ext[3] - ext[2])
for i, cor in enumerate([E.PRETO, "white", E.PRETO, "white"]):
    axe.add_patch(Rectangle((bx + i * 125_000, by), 125_000, 22_000, facecolor=cor,
                            edgecolor=E.PRETO, linewidth=0.5, zorder=12))
for km in (0, 250, 500):
    axe.text(bx + km * 1000, by + 45_000, f"{km}", ha="center", fontsize=5.5,
             color=E.PRETO, zorder=12, path_effects=HALO)
axe.text(bx + 520_000, by + 11_000, "km", va="center", fontsize=5.5, color=E.PRETO,
         zorder=12, path_effects=HALO)

# quadro de visão geral no mapa-múndi (área do destaque)
t_volta = Transformer.from_crs(CRS_EUROPA, CRS_MUNDO, always_xy=True)
xs = np.r_[np.linspace(ext[0], ext[1], 50), np.full(50, ext[1]),
           np.linspace(ext[1], ext[0], 50), np.full(50, ext[0])]
ys = np.r_[np.full(50, ext[2]), np.linspace(ext[2], ext[3], 50),
           np.full(50, ext[3]), np.linspace(ext[3], ext[2], 50)]
ox, oy = t_volta.transform(xs, ys)
ax.add_patch(Polygon(np.column_stack([ox, oy]), closed=True, fill=False,
                     edgecolor=E.PRETO, linewidth=0.7, zorder=8))
ax.annotate("Destaque →", (max(ox), max(oy)), xytext=(3, 2), textcoords="offset points",
            fontsize=6.2, fontfamily=ESTREITA, fontweight="bold", color=E.PRETO,
            path_effects=HALO, zorder=10)

# ---------------------------------------------------------------------------
# Faixa inferior: legenda, gráfico e destaques
# ---------------------------------------------------------------------------
fy = my + mh + 7          # topo da faixa inferior (mm)


def titulo_bloco(x, y, s, sub=None):
    texto_mm(fig, x, y, s, fontsize=7.4, fontfamily=ESTREITA, fontweight="bold",
             color=E.PRETO)
    if sub:
        texto_mm(fig, x, y + 3.7, sub, fontsize=6.2, color=E.CINZA_TEXTO)


# Legenda de cor (década de estreia)
titulo_bloco(10, fy, "DÉCADA DA ESTREIA DO CIRCUITO", "mais claro = mais antigo")
axl = eixo_mm(fig, 9, fy + 6, 70, 11)
axl.set_xlim(0, 8)
axl.set_ylim(0, 1)
axl.set_axis_off()
for i, d in enumerate(E.DECADAS):
    axl.scatter(i + 0.5, 0.66, s=(4.4 * PT_POR_MM) ** 2, color=E.COR_DECADA[d],
                edgecolors="white", linewidths=0.5)
    axl.text(i + 0.5, 0.05, f"{d}", ha="center", fontsize=6.3, color=E.PRETO)

# Legenda de tamanho
titulo_bloco(10, fy + 24, "NÚMERO DE GPs NO CIRCUITO", "área do círculo proporcional")
axt = eixo_mm(fig, 10, fy + 30, 66, 13)
axt.set_xlim(0, 66)
axt.set_ylim(0, 13)
axt.set_aspect("equal")
axt.set_axis_off()
base_y = 0.6
for n in (76, 30, 5):
    r_mm = D_MAX_MM / 2 * np.sqrt(n / MAX_GPS)
    axt.add_patch(plt.Circle((6, base_y + r_mm), r_mm, facecolor="none",
                             edgecolor=E.CINZA_TEXTO, linewidth=0.6))
    axt.plot([6, 14], [base_y + 2 * r_mm] * 2, color=E.CINZA_CLARO, linewidth=0.4)
    axt.text(14.6, base_y + 2 * r_mm, f"{n} GPs", va="center", fontsize=6.2, color=E.PRETO)
axt.add_patch(plt.Circle((32, 5), 2.1, facecolor=E.CORES_DECADA[3],
                         edgecolor=E.PRETO, linewidth=0.9))
axt.text(35.2, 5, "contorno escuro:\nno calendário de 2026", va="center", fontsize=6.2,
         color=E.PRETO, linespacing=1.15)

# Legenda do fundo (países)
titulo_bloco(10, fy + 50, "PAÍSES")
for j, (cor, rot) in enumerate([(E.TERRA_GP, f"já receberam GP ({resumo['paises']})"),
                                 (E.TERRA, "nunca receberam GP")]):
    fig.add_artist(Rectangle((10 / LARGURA_MM, 1 - (fy + 56.5 + j * 5) / ALTURA_MM),
                             6 / LARGURA_MM, 3.4 / ALTURA_MM, transform=fig.transFigure,
                             facecolor=cor, edgecolor=E.CINZA_CLARO, linewidth=0.3))
    texto_mm(fig, 18, fy + 55.6 + j * 5, rot, fontsize=6.2, color=E.PRETO)

# Gráfico: % dos GPs disputados fora da Europa, por década
gx = 88
titulo_bloco(gx, fy, "GPs DISPUTADOS FORA DA EUROPA", "% das corridas de cada década")
axg = eixo_mm(fig, gx, fy + 10, 62, 52)
dec = [r["decada"] for r in est["gps_por_decada"]]
fora = [100 - r["pct_europa"] for r in est["gps_por_decada"]]
axg.bar(range(len(dec)), fora, width=0.64, color=E.VERMELHO, zorder=3)
axg.axhline(50, color=E.CINZA_CLARO, linewidth=0.6, linestyle=(0, (2, 2)), zorder=2)
axg.text(-0.45, 51.5, "metade das corridas", fontsize=5.8, color=E.CINZA_TEXTO,
         va="bottom")
for i, v in enumerate(fora):
    if i in (0, len(fora) - 2, len(fora) - 1):
        axg.text(i, v + 1.8, f"{v:.0f}%", ha="center", fontsize=6.6, fontweight="bold",
                 color=E.PRETO)
axg.set_xticks(range(len(dec)), [f"{d}" for d in dec], fontsize=6.0)
axg.set_xlim(-0.6, len(dec) - 0.4)
axg.set_ylim(0, 66)
axg.set_yticks([])
for s in ["top", "right", "left"]:
    axg.spines[s].set_visible(False)
axg.spines["bottom"].set_color(E.CINZA_CLARO)
axg.tick_params(axis="x", length=0, pad=2, colors=E.PRETO)

# Destaques
dx0 = 158
titulo_bloco(dx0, fy, "DESTAQUES")
top = est["top10"]
gpd_dec = {r["decada"]: r for r in est["gps_por_decada"]}
pct = lambda v: f"{v:.0f}%"
interlagos = next(r for r in est["brasil"] if r["nome"].startswith("Autódromo José"))
destaques = [
    (f"{europa['pct_gps_europa']:.0f}%",
     f"dos {europa['gps_total']:,} GPs foram na Europa.\n".replace(",", ".")
     + f"Eram {pct(gpd_dec[1950]['pct_europa'])} nos anos 1950 e "
     f"{pct(gpd_dec[2010]['pct_europa'])}\nnos anos 2010."),
    (f"{n_novos_fora} de {n_novos}",
     "circuitos estreantes desde 2000\nficam fora da Europa: Oriente Médio,\nÁsia e EUA."),
    (f"{top[0]['n_gps']}",
     f"GPs em Monza, o recordista.\nInterlagos é o {est['ranking_interlagos'][0]['posicao']}º, "
     f"com {interlagos['n_gps']} GPs\ndesde {interlagos['primeiro_ano']}."),
]
for i, (num, txt) in enumerate(destaques):
    yy = fy + 5 + i * 22
    texto_mm(fig, dx0, yy + 7.5, num, fontsize=18, fontfamily=ESTREITA, fontweight="bold",
             color=E.VERMELHO, va="baseline")
    texto_mm(fig, dx0, yy + 9.6, txt, fontsize=6.4, color=E.PRETO, va="top",
             linespacing=1.2)

# Notas (coluna direita, abaixo do destaque)
nx, ny = ex, ey + eh + 5
notas = (
    "NOTAS\n"
    "• Em 2026, os GPs do Bahrein e da Arábia Saudita foram\n"
    "  cancelados por causa do conflito no Oriente Médio; o GP\n"
    "  do Bahrein foi disputado em Sepang, na Malásia.\n"
    "• Indianápolis soma as 500 Milhas de 1950–60, que valiam\n"
    "  pelo Mundial, e o GP dos EUA de 2000–07.\n"
    "• Circuitos da mesma cidade contam separado\n"
    "  (ex.: Barcelona tem 3: Catalunya, Montjuïc e Pedralbes).\n"
    "• Mesmo no Destaque, alguns círculos se sobrepõem: Spa e\n"
    "  Nürburgring ficam a só 70 km um do outro (medido no PostGIS)."
)
texto_mm(fig, nx, ny, notas, fontsize=6.0, color=E.CINZA_TEXTO, va="top", linespacing=1.3)

# Créditos (rodapé)
nomes = (", ".join(grupo[:-1]) + " e " + grupo[-1] if len(grupo) > 1
         else (grupo[0] if grupo else "[nomes do grupo]"))
creditos = (f"Dados: API Jolpica-F1 (sucessora da Ergast), coleta em {data_coleta} · "
            "Base cartográfica: Natural Earth 1:50 milhões · Banco de dados: PostgreSQL/PostGIS · "
            "Projeções: Equal Earth (EPSG:8857); destaque: ETRS89-LAEA Europe (EPSG:3035)\n"
            f"Elaboração: {nomes} · CSI803 Banco de Dados Geográficos · UFOP · 2026")
fig.add_artist(Line2D([10 / LARGURA_MM, 287 / LARGURA_MM], [1 - 196 / ALTURA_MM] * 2,
                      transform=fig.transFigure, color=E.PRETO, linewidth=0.6))
texto_mm(fig, 10, 199.2, creditos, fontsize=6.0, color=E.CINZA_TEXTO, va="top",
         linespacing=1.45)

ENTREGA.mkdir(exist_ok=True)
fig.savefig(ENTREGA / "pagina2_mapa.pdf")
fig.savefig(ENTREGA / "pagina2_mapa.png", dpi=300)
print("Gravados: entrega/pagina2_mapa.pdf e entrega/pagina2_mapa.png")
