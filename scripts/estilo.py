"""Identidade visual comum ao mapa, aos diagramas e ao PDF (cores e fontes).

Inspirada na F1 (preto, vermelho, branco), sem usar o logotipo oficial.
"""
from pathlib import Path

from matplotlib import font_manager, rcParams

# Cores de base
PRETO = "#15151e"
VERMELHO = "#e10600"
CINZA_TEXTO = "#4a4a55"
CINZA_CLARO = "#8a8a94"
OCEANO = "#f3f5f7"
TERRA = "#e8e6e1"          # país que nunca recebeu GP
TERRA_GP = "#d6d2ca"       # país que já recebeu GP
CONTORNO = "#ffffff"
GRATICULA = "#dde2e8"

# Rampa sequencial (uma família de cor, do claro ao escuro) para a década de
# estreia do circuito: anos 1950 = dourado claro ... anos 2020 = bordô.
# Gerada em OKLCH com luminosidade decrescente e constante entre os passos.
DECADAS = [1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020]
CORES_DECADA = ["#e0a26f", "#d8864c", "#d06928", "#c44a00",
                "#b32b00", "#9a1300", "#7c0911", "#5c0d17"]
COR_DECADA = dict(zip(DECADAS, CORES_DECADA))


def rotulo_decada(decada):
    return f"anos {decada}"


def configurar_fontes():
    """Usa Arial Narrow (títulos/rótulos) e Segoe UI (texto) se existirem no
    sistema; senão, cai para as fontes padrão do matplotlib (DejaVu)."""
    disponiveis = {f.name for f in font_manager.fontManager.ttflist}
    for pasta in [Path("C:/Windows/Fonts")]:
        if pasta.exists():
            for arq in ["ARIALN.TTF", "ARIALNB.TTF", "segoeui.ttf", "segoeuib.ttf", "seguisb.ttf"]:
                if (pasta / arq).exists():
                    font_manager.fontManager.addfont(str(pasta / arq))
            disponiveis = {f.name for f in font_manager.fontManager.ttflist}
    estreita = "Arial Narrow" if "Arial Narrow" in disponiveis else "DejaVu Sans"
    texto = "Segoe UI" if "Segoe UI" in disponiveis else "DejaVu Sans"
    rcParams["font.family"] = texto
    rcParams["pdf.fonttype"] = 42      # fontes embutidas como TrueType no PDF
    rcParams["svg.fonttype"] = "none"
    return estreita, texto
