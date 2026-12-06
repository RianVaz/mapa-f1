"""Desenha os diagramas OMT-G do projeto (notação das aulas de CSI803):

    docs/img/omtg_classes.png        Diagrama de Classes
    docs/img/omtg_transformacao.png  Diagrama de Transformação
    docs/img/omtg_apresentacao.png   Diagrama de Apresentação

Notação usada (como nos slides e no OMT-G Designer):
  - classe = retângulo com 3 partes (nome / atributos / métodos);
  - pictograma no canto do nome: quadrado = polígono, estrela = ponto;
    classe convencional sem pictograma;
  - atributo-chave marcado com "(PK)";
  - associação simples = linha contínua; relacionamento espacial = linha
    tracejada, com o nome do relacionamento e a cardinalidade;
  - no Diagrama de Transformação, classe com contorno tracejado = não
    armazenada (no banco ela é uma VIEW);
  - no Diagrama de Apresentação, a apresentação fica num retângulo tracejado
    (topo: classe, apresentação e finalidade; embaixo: simbologia e detalhes).

Uso: python scripts/gerar_diagramas.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle

import estilo as E

SAIDA = Path("docs/img")
ESTREITA, TEXTO = E.configurar_fontes()
LINHA = "#222222"


# ---------------------------------------------------------------------------
# primitivas da notação
# ---------------------------------------------------------------------------
def pictograma(ax, x, y, tipo, t=0.9):
    """Pictograma OMT-G no canto superior esquerdo da classe (x, y = canto)."""
    ax.add_patch(Rectangle((x, y - t * 1.25), t * 1.25, t * 1.25, fill=False,
                           edgecolor=LINHA, linewidth=0.8))
    cx, cy = x + t * 0.625, y - t * 0.625
    if tipo == "poligono":
        ax.add_patch(Rectangle((cx - t * 0.33, cy - t * 0.33), t * 0.66, t * 0.66,
                               fill=False, edgecolor=LINHA, linewidth=0.8))
    elif tipo == "ponto":
        import numpy as np
        pts = []
        for i, a in enumerate(np.linspace(np.pi / 2, np.pi / 2 + 2 * np.pi, 11)[:-1]):
            r = t * 0.42 if i % 2 == 0 else t * 0.17
            pts.append((cx + r * np.cos(a), cy + r * np.sin(a)))
        ax.add_patch(Polygon(pts, closed=True, fill=False, edgecolor=LINHA, linewidth=0.7))


def classe(ax, x, y, w, nome, atributos, metodos=(), tipo=None, tracejada=False,
           cor="white", h_nome=2.0, h_linha=1.05, u=1.0, fs_nome=8.6, fs_attr=6.9):
    """Desenha uma classe com o canto superior esquerdo em (x, y). Devolve a caixa.
    u = escala das margens internas e do pictograma (1 = unidades do diagrama grande)."""
    estilo = (0, (4, 2.5)) if tracejada else "solid"
    h_attr = max(1, len(atributos)) * h_linha + 0.7 * u
    h_met = max(1, len(metodos)) * h_linha + 0.5 * u
    h = h_nome + h_attr + h_met
    for yy, hh in [(y - h_nome, h_nome), (y - h_nome - h_attr, h_attr), (y - h, h_met)]:
        ax.add_patch(Rectangle((x, yy), w, hh, facecolor=cor, edgecolor=LINHA,
                               linewidth=0.9, linestyle=estilo))
    if tipo:
        pictograma(ax, x + 0.35 * u, y - 0.35 * u, tipo, t=0.9 * u)
    ax.text(x + w / 2 + (0.6 * u if tipo else 0), y - h_nome / 2, nome, ha="center",
            va="center", fontsize=fs_nome, fontweight="bold", fontfamily=ESTREITA)
    for i, a in enumerate(atributos):
        ax.text(x + 0.5 * u, y - h_nome - 0.45 * u - (i + 0.5) * h_linha, a, va="center",
                fontsize=fs_attr, fontfamily=TEXTO)
    for i, m in enumerate(metodos):
        ax.text(x + 0.5 * u, y - h_nome - h_attr - 0.25 * u - (i + 0.5) * h_linha, m,
                va="center", fontsize=fs_attr - 0.3, fontfamily=TEXTO, style="italic",
                color=E.CINZA_TEXTO)
    return dict(x=x, y=y, w=w, h=h, cx=x + w / 2, cy=y - h / 2)


def ligacao(ax, p1, p2, tracejada=False, seta=False, cor=LINHA):
    estilo = (0, (4, 2.5)) if tracejada else "solid"
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>" if seta else "-",
                                 mutation_scale=9, color=cor, linewidth=0.9,
                                 linestyle=estilo, shrinkA=0, shrinkB=0))


def figura(largura, altura, w_cm, h_cm):
    fig = plt.figure(figsize=(w_cm / 2.54, h_cm / 2.54))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, largura)
    ax.set_ylim(0, altura)
    ax.set_aspect("equal")
    ax.set_axis_off()
    return fig, ax


def salvar(fig, nome):
    SAIDA.mkdir(parents=True, exist_ok=True)
    fig.savefig(SAIDA / f"{nome}.png", dpi=300, facecolor="white")
    fig.savefig(SAIDA / f"{nome}.pdf", facecolor="white")
    plt.close(fig)
    print(f"  {SAIDA / nome}.png / .pdf")


# ---------------------------------------------------------------------------
# 1. Diagrama de Classes
# ---------------------------------------------------------------------------
def diagrama_classes():
    fig, ax = figura(46, 21, 15.5, 7.1)
    corrida = classe(ax, 1, 19.5, 13, "CORRIDA",
                     ["temporada: INTEGER (PK)", "etapa: INTEGER (PK)", "nome_gp: TEXT",
                      "data: DATE", "url: TEXT"])
    circuito = classe(ax, 18.5, 19.5, 13, "CIRCUITO",
                      ["circuit_id: TEXT (PK)", "nome: TEXT", "cidade: TEXT",
                       "pais_api: TEXT", "url: TEXT"], tipo="ponto")
    pais = classe(ax, 33, 12.5, 12, "PAÍS",
                  ["adm0_a3: TEXT (PK)", "nome: TEXT", "nome_pt: TEXT", "continente: TEXT"],
                  tipo="poligono")
    # associação simples CORRIDA -- CIRCUITO ("realizada em")
    yl = 19.5 - 2.0 - 2.2
    ligacao(ax, (14, yl), (18.5, yl))
    ax.text(16.25, yl + 0.55, "realizada em", ha="center", fontsize=6.6, fontfamily=TEXTO)
    ax.annotate("", (17.6, yl + 1.25), (15.0, yl + 1.25),
                arrowprops=dict(arrowstyle="-|>", color=LINHA, lw=0.7, mutation_scale=7))
    ax.text(14.3, yl - 0.75, "1..*", fontsize=6.5)
    ax.text(17.5, yl - 0.75, "1", fontsize=6.5)
    # relacionamento espacial CIRCUITO -- PAÍS ("dentro de")
    x_c = circuito["x"] + circuito["w"] * 0.62
    y_c = circuito["y"] - circuito["h"]
    y_p = pais["y"] - 2.0 - 1.6
    ligacao(ax, (x_c, y_c), (x_c, y_p), tracejada=True)
    ligacao(ax, (x_c, y_p), (pais["x"], y_p), tracejada=True)
    ax.text(x_c - 0.4, y_c - 1.2, "0..*", fontsize=6.5, ha="right")
    ax.text(pais["x"] - 0.5, y_p + 0.45, "1", fontsize=6.5, ha="right")
    ax.text(x_c + 0.6, (y_c + y_p) / 2 - 0.2, '"dentro de"', fontsize=6.8, fontfamily=TEXTO,
            fontweight="bold")
    # legenda da notação
    ax.text(1, 3.2, "Notação OMT-G:", fontsize=6.6, fontweight="bold")
    pictograma(ax, 7.2, 3.95, "ponto", t=0.75)
    ax.text(8.5, 3.2, "geo-objeto ponto", fontsize=6.4)
    pictograma(ax, 15.6, 3.95, "poligono", t=0.75)
    ax.text(16.9, 3.2, "geo-objeto polígono", fontsize=6.4)
    ax.text(25.2, 3.2, "sem pictograma = classe convencional", fontsize=6.4)
    ligacao(ax, (1, 1.4), (4.5, 1.4))
    ax.text(5, 1.15, "associação simples", fontsize=6.4)
    ligacao(ax, (13.5, 1.4), (17, 1.4), tracejada=True)
    ax.text(17.5, 1.15, "relacionamento espacial (restrição de integridade no banco)",
            fontsize=6.4)
    salvar(fig, "omtg_classes")


def diagrama_classes_compacto():
    """Versão para a página 1 do PDF: 86 x 58 mm, fontes em tamanho real."""
    fig, ax = figura(86, 58, 8.6, 5.8)
    k = dict(u=2.9, h_nome=5.6, h_linha=3.3, fs_nome=7.8, fs_attr=6.6)
    topo = 57.2
    classe(ax, 0.6, topo, 27, "CORRIDA", ["temporada (PK)", "etapa (PK)", "nome_gp", "data"], **k)
    circuito = classe(ax, 51, topo, 34, "CIRCUITO",
                      ["circuit_id (PK)", "nome", "cidade", "pais_api"], tipo="ponto", **k)
    pais = classe(ax, 51, 23.3, 34, "PAÍS", ["adm0_a3 (PK)", "nome_pt", "continente"],
                  tipo="poligono", **k)
    yl = topo - 5.6 - 6.0
    ligacao(ax, (27.6, yl), (51, yl))
    ax.text(37.5, yl + 1.6, "realizada em", ha="center", fontsize=6.4)
    ligacao(ax, (44.0, yl + 2.7), (48.0, yl + 2.7), seta=True)
    ax.text(28.4, yl - 3.0, "1..*", fontsize=6.2)
    ax.text(49.6, yl - 3.0, "1", fontsize=6.2, ha="right")
    x_c = 68
    y_c = circuito["y"] - circuito["h"]
    ligacao(ax, (x_c, y_c), (x_c, pais["y"]), tracejada=True)
    ax.text(x_c + 1.5, (y_c + pais["y"]) / 2, '"dentro de"', fontsize=6.6, fontweight="bold",
            va="center")
    ax.text(x_c - 1.2, y_c - 2.3, "0..*", fontsize=6.2, ha="right")
    ax.text(x_c - 1.2, pais["y"] + 1.3, "1", fontsize=6.2, ha="right")
    # legenda da notação
    pictograma(ax, 0.8, 18.0, "ponto", t=2.6)
    ax.text(5.2, 16.3, "geo-objeto ponto", fontsize=6.2, va="center")
    pictograma(ax, 0.8, 12.6, "poligono", t=2.6)
    ax.text(5.2, 10.9, "geo-objeto polígono", fontsize=6.2, va="center")
    ax.text(0.8, 5.8, "sem pictograma: classe convencional", fontsize=6.2, va="center")
    ligacao(ax, (0.8, 1.8), (6.5, 1.8))
    ax.text(7.5, 1.8, "associação", fontsize=6.2, va="center")
    ligacao(ax, (21.5, 1.8), (27.2, 1.8), tracejada=True)
    ax.text(28.2, 1.8, "relac. espacial", fontsize=6.2, va="center")
    salvar(fig, "omtg_classes_compacto")


# ---------------------------------------------------------------------------
# 2. Diagrama de Transformação
# ---------------------------------------------------------------------------
def diagrama_transformacao():
    fig, ax = figura(48, 24, 16, 8.0)
    classe(ax, 0.5, 23, 10.5, "CORRIDA", ["temporada", "data", "circuit_id"])
    circuito = classe(ax, 0.5, 15.4, 10.5, "CIRCUITO", ["circuit_id", "geom (ponto)"],
                      tipo="ponto")
    pais = classe(ax, 0.5, 8.0, 10.5, "PAÍS", ["continente", "geom (polígono)"],
                  tipo="poligono")
    realizada = classe(ax, 17, 23, 12, "CORRIDA_REALIZADA",
                       ["corridas com data ≤ data de corte"], tracejada=True)
    circ_gp = classe(ax, 34.5, 18.2, 13, "CIRCUITO_GP",
                     ["n_gps = count(CORRIDA_REALIZADA)", "primeiro_ano = min(temporada)",
                      "ultimo_ano = max(temporada)", "decada = (primeiro_ano / 10) × 10",
                      "continente (de PAÍS)", "ativo (calendário 2026)"],
                     tipo="ponto", tracejada=True)
    centro = classe(ax, 17, 11.2, 12, "CENTRO_DECADA",
                    ["centro médio esférico dos", "GPs de cada década"], tipo="ponto",
                    tracejada=True)
    # Seleção
    ligacao(ax, (11, 20.5), (17, 20.5), seta=True)
    ax.text(14, 21.0, "Seleção (AE)", ha="center", fontsize=6.4, fontweight="bold")
    ax.text(14, 19.4, "data ≤ data_corte", ha="center", fontsize=6.0, color=E.CINZA_TEXTO)
    # Agregação
    ligacao(ax, (29, 20.0), (34.5, 16.4), seta=True)
    ax.text(31.0, 20.7, "Agregação (GC)", ha="left", fontsize=6.4, fontweight="bold")
    ax.text(31.0, 19.8, "por circuito", ha="left", fontsize=6.0, color=E.CINZA_TEXTO)
    # geometria do circuito
    ligacao(ax, (11, 12.6), (34.5, 12.6), seta=True)
    ax.text(31.0, 13.0, "geometria", ha="center", fontsize=6.0, color=E.CINZA_TEXTO)
    # Superposição com PAÍS
    y_s = 3.4
    ligacao(ax, (11, y_s), (40.5, y_s))
    ligacao(ax, (40.5, y_s), (40.5, circ_gp["y"] - circ_gp["h"]), seta=True)
    ax.text(25.7, y_s - 1.15, "Superposição (A): ponto dentro de polígono → continente",
            ha="center", fontsize=6.4, fontweight="bold")
    # Centro médio por década
    ligacao(ax, (11, 9.6), (17, 9.6), seta=True)
    ligacao(ax, (23, realizada["y"] - realizada["h"]), (23, centro["y"]), seta=True)
    ax.text(23.5, 16.4, "Análise espacial (AE):", fontsize=6.4, fontweight="bold")
    ax.text(23.5, 15.5, "média dos vetores 3D", fontsize=6.0, color=E.CINZA_TEXTO)
    ax.text(0.5, 0.5, "Contorno tracejado = classe derivada não armazenada (VIEW no PostGIS). "
            "AE = análise espacial · GC = generalização cartográfica · A = operador auxiliar.",
            fontsize=6.0, color=E.CINZA_TEXTO)
    salvar(fig, "omtg_transformacao")


# ---------------------------------------------------------------------------
# 3. Diagrama de Apresentação
# ---------------------------------------------------------------------------
def apresentacao(ax, x, y, w, h_topo, h_corpo, topo, simbolos, detalhes, w_simb):
    tr = (0, (4, 2.5))
    ax.add_patch(Rectangle((x, y - h_topo), w, h_topo, fill=False, edgecolor=LINHA,
                           linewidth=0.9, linestyle=tr))
    ax.add_patch(Rectangle((x, y - h_topo - h_corpo), w_simb, h_corpo, fill=False,
                           edgecolor=LINHA, linewidth=0.9, linestyle=tr))
    ax.add_patch(Rectangle((x + w_simb, y - h_topo - h_corpo), w - w_simb, h_corpo,
                           fill=False, edgecolor=LINHA, linewidth=0.9, linestyle=tr))
    for i, t in enumerate(topo):
        ax.text(x + w / 2, y - 0.8 - i * 0.95, t, ha="center", va="center", fontsize=6.6,
                fontweight="bold" if i == 0 else "normal", fontfamily=TEXTO)
    simbolos(ax, x, y - h_topo, w_simb, h_corpo)
    ax.text(x + w_simb + 0.5, y - h_topo - 0.6, detalhes, va="top", fontsize=6.0,
            fontfamily=TEXTO, linespacing=1.35)


def diagrama_apresentacao():
    fig, ax = figura(48, 24, 16, 8.0)
    circ = classe(ax, 0.5, 21.5, 10, "CIRCUITO_GP", ["n_gps", "decada", "ativo"],
                  tipo="ponto", tracejada=True)
    pais = classe(ax, 0.5, 8.2, 10, "PAÍS_GP", ["recebeu_gp"], tipo="poligono",
                  tracejada=True)

    def simb_circ(ax, x, y, w, h):
        import numpy as np
        for i, (d, cor) in enumerate(zip(E.DECADAS, E.CORES_DECADA)):
            yy = y - 0.9 - i * 1.15
            ax.add_patch(plt.Circle((x + 1.0, yy), 0.42, color=cor))
            ax.text(x + 1.8, yy, f"anos {d}", va="center", fontsize=5.6)
        for j, n in enumerate((76, 30, 5)):
            r = 1.6 * np.sqrt(n / 76)
            ax.add_patch(plt.Circle((x + 7.6, y - h + 0.6 + r), r, fill=False,
                                    edgecolor=LINHA, linewidth=0.6))
        ax.text(x + 9.6, y - h + 3.4, "76", fontsize=5.4)
        ax.text(x + 9.6, y - h + 1.0, "5", fontsize=5.4)

    def simb_pais(ax, x, y, w, h):
        for i, (cor, rot) in enumerate([(E.TERRA_GP, "já recebeu GP"),
                                        (E.TERRA, "nunca recebeu")]):
            ax.add_patch(Rectangle((x + 0.6, y - 1.6 - i * 1.6), 1.5, 1.0, facecolor=cor,
                                   edgecolor="white"))
            ax.text(x + 2.5, y - 1.1 - i * 1.6, rot, va="center", fontsize=5.8)

    apresentacao(ax, 15.5, 23.4, 32, 3.4, 10.6,
                 ["CIRCUITO_GP", "Círculos proporcionais",
                  "Mapa temático impresso (A4 paisagem)"],
                 simb_circ,
                 "Símbolo = círculo; ÁREA proporcional a n_gps\n"
                 "(diâmetro máx. 9 mm = 76 GPs, mesma escala\n"
                 "no mundo e no destaque da Europa).\n"
                 "Cor = Classificar(decada): rampa sequencial\n"
                 "{#e0a26f … #5c0d17}, 8 classes.\n"
                 "Contorno: preto 0,75 pt se ativo = true;\n"
                 "branco 0,45 pt nos demais. Opacidade 92%.\n"
                 "Ordem: n_gps decrescente (grandes embaixo).\n"
                 "Rótulo \"nome n_gps\" nos maiores circuitos.\n"
                 "Projeções: Equal Earth (EPSG:8857) e\n"
                 "ETRS89-LAEA Europe (EPSG:3035) no destaque.", 11.5)
    apresentacao(ax, 15.5, 8.6, 32, 2.5, 4.2,
                 ["PAÍS_GP", "Mapa de fundo"],
                 simb_pais,
                 "Preenchimento = Classificar(recebeu_gp):\n"
                 "{#d6d2ca, #e8e6e1}; contorno branco 0,25 pt;\n"
                 "oceano #f3f5f7 e gratícula de 30°.", 11.5)
    for c, ys in [(circ, 17.6), (pais, 5.6)]:
        ligacao(ax, (10.5, ys), (13.0, ys), tracejada=True)
        ligacao(ax, (13.0, ys), (15.5, ys), tracejada=True, seta=True)
    ax.text(12.9, 18.3, "Simbolizar(n_gps)", ha="center", fontsize=5.6)
    ax.text(12.9, 16.45, "Classificar(decada)", ha="center", fontsize=5.6)
    ax.text(12.9, 6.3, "Classificar(", ha="center", fontsize=5.6)
    ax.text(12.9, 4.5, "recebeu_gp)", ha="center", fontsize=5.6)
    salvar(fig, "omtg_apresentacao")


if __name__ == "__main__":
    print("Diagramas OMT-G:")
    diagrama_classes()
    diagrama_classes_compacto()
    diagrama_transformacao()
    diagrama_apresentacao()
