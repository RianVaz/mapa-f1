"""Gera a página 1 (texto) e junta com a página 2 (mapa) no PDF de entrega.

Saídas:
    entrega/pagina1_texto.pdf
    entrega/mapa_f1.pdf        <- arquivo para entregar no Moodle (2 páginas, A4 paisagem)

Os números do texto vêm de dados/tratados/estatisticas.json (consultas do PostGIS),
então o texto acompanha automaticamente uma nova coleta.

Uso (depois de gerar_diagramas.py e gerar_mapa.py):
    python scripts/gerar_pdf.py
"""
import json
from datetime import date
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, FrameBreak, Image, PageTemplate,
                                Paragraph, Spacer)

import estilo as E

TRATADOS = Path("dados/tratados")
ENTREGA = Path("entrega")
REPO = "github.com/RianVaz/mapa-f1"

# ---------------------------------------------------------------------------
# fontes (Arial Narrow + Segoe UI no Windows; Helvetica como alternativa)
# ---------------------------------------------------------------------------
FONTES = Path("C:/Windows/Fonts")
try:
    pdfmetrics.registerFont(TTFont("Estreita", str(FONTES / "ARIALN.TTF")))
    pdfmetrics.registerFont(TTFont("Estreita-B", str(FONTES / "ARIALNB.TTF")))
    pdfmetrics.registerFont(TTFont("Texto", str(FONTES / "segoeui.ttf")))
    pdfmetrics.registerFont(TTFont("Texto-B", str(FONTES / "segoeuib.ttf")))
    pdfmetrics.registerFont(TTFont("Texto-I", str(FONTES / "segoeuii.ttf")))
    pdfmetrics.registerFontFamily("Texto", normal="Texto", bold="Texto-B", italic="Texto-I",
                                  boldItalic="Texto-B")
    F_EST, F_EST_B, F_TXT = "Estreita", "Estreita-B", "Texto"
except Exception:                     # Linux/Mac sem essas fontes
    F_EST, F_EST_B, F_TXT = "Helvetica", "Helvetica-Bold", "Helvetica"

PRETO, VERMELHO, CINZA = HexColor(E.PRETO), HexColor(E.VERMELHO), HexColor(E.CINZA_TEXTO)

# ---------------------------------------------------------------------------
# números
# ---------------------------------------------------------------------------
est = json.loads((TRATADOS / "estatisticas.json").read_text(encoding="utf-8"))
res, eur = est["resumo"][0], est["europa"][0]
dec = {r["decada"]: r for r in est["por_decada"]}
gpd = {r["decada"]: r for r in est["gps_por_decada"]}
centro = {r["decada"]: r for r in est["centro_decada"]}
novos = est["novos_desde_2000"]
top = est["top10"]
interlagos = next(r for r in est["brasil"] if r["nome"].startswith("Autódromo José"))
jacare = next(r for r in est["brasil"] if "Nelson Piquet" in r["nome"])
coleta = date.fromisoformat(res["data_coleta"]).strftime("%d/%m/%Y")
grupo_txt = Path("grupo.txt")
grupo = [n.strip() for n in grupo_txt.read_text(encoding="utf-8").splitlines()
         if n.strip() and not n.startswith("#")] if grupo_txt.exists() else []


def mil(n):
    return f"{n:,}".replace(",", ".")


def pct(v):
    return f"{v:.0f}%"


n_novos = len(novos)
n_novos_fora = sum(not r["europa"] for r in novos)
km_2010 = centro[2010]["km_desde_1950s"]
km_2020 = centro[2020]["km_desde_1950s"]

# ---------------------------------------------------------------------------
# estilos
# ---------------------------------------------------------------------------
corpo = ParagraphStyle("corpo", fontName=F_TXT, fontSize=8.5, leading=11.1,
                       textColor=PRETO, alignment=TA_LEFT, spaceAfter=2.2)
item = ParagraphStyle("item", parent=corpo, leftIndent=8, bulletIndent=0,
                      bulletFontName=F_EST_B, bulletColor=VERMELHO, bulletFontSize=8)
secao = ParagraphStyle("secao", fontName=F_EST_B, fontSize=11, leading=13,
                       textColor=PRETO, spaceBefore=5, spaceAfter=3.5)
legenda = ParagraphStyle("legenda", parent=corpo, fontSize=7.0, leading=8.9,
                         textColor=CINZA)


def S(num, titulo):
    return Paragraph(f'<font color="{E.VERMELHO}">{num}</font>&nbsp;&nbsp;{titulo.upper()}',
                     secao)


def B(texto):
    return Paragraph(texto, item, bulletText="▪")


def P(texto, estilo=corpo):
    return Paragraph(texto, estilo)


# ---------------------------------------------------------------------------
# conteúdo
# ---------------------------------------------------------------------------
historia = [
    # coluna 1 -----------------------------------------------------------------
    S("1", "Fonte dos dados"),
    B("<b>Circuitos e corridas:</b> API <b>Jolpica-F1</b> (api.jolpi.ca/ergast/f1), base aberta "
      "mantida por voluntários, sucessora da Ergast F1 API (desligada em 2025). Endpoints "
      f"<i>/circuits</i> ({res['circuitos']} circuitos, com nome, cidade, país e coordenadas) e "
      f"<i>/races</i> ({mil(res['gps'])} GPs de 1950 a 2026, com temporada, etapa, data e circuito)."),
    B("<b>Países:</b> <b>Natural Earth</b>, camada <i>ne_50m_admin_0_countries</i> "
      "(1:50 milhões, domínio público), com nome em português e continente."),
    B(f"<b>Coleta em {coleta}</b>, logo depois do GP de Abu Dhabi, última etapa de 2026: "
      f"as {res['temporadas']} temporadas do Mundial estão completas."),
    S("2", "Extração e preparação"),
    B("Um script <b>Python</b> (requests, pandas, geopandas) baixa a API página por página "
      "(100 registros por requisição) e guarda as respostas brutas em JSON, para o processo "
      "poder ser repetido."),
    B("Os JSON e o Natural Earth são carregados num banco <b>PostgreSQL/PostGIS</b>. O próprio "
      "banco cruza cada circuito com o polígono do seu país (relacionamento espacial "
      "<i>dentro de</i>) e obtém o continente. Seis circuitos à beira-mar caíram até 4 km fora "
      "do litoral generalizado e foram ligados ao país mais próximo."),
    B("<i>Views</i> agregam as corridas por circuito: número de GPs, primeiro e último ano, "
      "<b>década de estreia</b> e se o circuito está no calendário de 2026."),
    B("O resultado é exportado em GeoPackage e desenhado em Python (matplotlib) na projeção "
      "<b>Equal Earth (EPSG:8857)</b>, de áreas iguais. O destaque da Europa usa "
      "<b>ETRS89-LAEA (EPSG:3035)</b>."),
    B("<b>Decisões:</b> Indianápolis entra (as 500 Milhas valeram pelo Mundial de 1950 a "
      "1960); circuitos da mesma cidade contam separado; “Europa” segue o continente do "
      "Natural Earth (Turquia e Azerbaijão ficam na Ásia)."),
    FrameBreak(),
    # coluna 2 -----------------------------------------------------------------
    S("3", "Modelagem do banco (OMT-G)"),
    Image("docs/img/omtg_classes_compacto.png", width=86 * mm, height=58 * mm),
    P("Diagrama de classes OMT-G: PAÍS (polígono) e CIRCUITO (ponto) são geo-objetos; "
      "CORRIDA é convencional.", legenda),
    Spacer(1, 3),
    B("<b>Esquema físico</b> (mapeamento conceitual-físico) no esquema próprio <i>f1</i>: "
      "<i>pais</i> (MultiPolygon, SRID 4326), <i>circuito</i> (Point, 4326) e <i>corrida</i>, "
      "com chaves primárias e estrangeiras e índices GiST."),
    B("<b>Restrições de integridade:</b> polígonos válidos (<i>ST_IsValid</i>, R10/R11), "
      "domínios (temporada ≥ 1950, data dentro da temporada) e um <b>gatilho</b> que só aceita "
      "um circuito dentro de um país (<i>ST_Covers</i>, com tolerância de 25 km no litoral)."),
    B("<b>Diagrama de transformação:</b> seleção das corridas já realizadas, agregação por "
      "circuito e superposição ponto-polígono viram <i>views</i> (classes não armazenadas)."),
    B("<b>Diagrama de apresentação:</b> CIRCUITO_GP com <i>Simbolizar(n_gps)</i> (área do "
      "círculo proporcional ao número de GPs) e <i>Classificar(década)</i> (rampa sequencial "
      "do dourado ao bordô). Os três diagramas e o SQL estão no repositório."),
    FrameBreak(),
    # coluna 3 -----------------------------------------------------------------
    S("4", "O que o mapa mostra"),
    B(f"<b>A F1 nasceu europeia.</b> Dos {dec[1950]['circuitos_novos']} circuitos estreados "
      f"nos anos 1950, {dec[1950]['na_europa']} ficam na Europa, e Monza ({top[0]['n_gps']} GPs), "
      f"Mônaco ({top[1]['n_gps']}), Silverstone ({top[2]['n_gps']}) e Spa ({top[3]['n_gps']}) "
      "correm desde o início: são os círculos grandes e claros."),
    B(f"A Europa ainda soma {eur['circuitos_europa']} dos {eur['circuitos_total']} circuitos e "
      f"<b>{pct(eur['pct_gps_europa'])} dos {mil(eur['gps_total'])} GPs</b>, mas a fatia "
      f"encolheu: eram {pct(gpd[1950]['pct_europa'])} das corridas nos anos 1950 e "
      f"{pct(gpd[2010]['pct_europa'])} nos anos 2010."),
    B(f"<b>Desde 2000, {n_novos_fora} dos {n_novos} circuitos novos ficam fora da Europa:</b> "
      "Oriente Médio (Bahrein, Abu Dhabi, Jeddah, Lusail), Ásia (Xangai, Singapura, Coreia, "
      "Índia, Baku) e EUA (Austin, Miami, Las Vegas). São os círculos pequenos e escuros: "
      "a expansão é recente e comercial. Exceções europeias: Valência, Sochi, Mugello e "
      "Portimão (substitutos na pandemia) e o Madring (2026)."),
    B(f"O “centro de gravidade” das corridas (média esférica calculada no PostGIS) andou "
      f"<b>{mil(km_2010)} km para leste</b> entre os anos 1950 e 2010; nos anos 2020 está a "
      f"{mil(km_2020)} km do ponto de partida."),
    B(f"<b>Brasil:</b> Interlagos é o {est['ranking_interlagos'][0]['posicao']}º circuito com "
      f"mais GPs ({interlagos['n_gps']}, desde {interlagos['primeiro_ano']}); Jacarepaguá recebeu "
      f"{jacare['n_gps']} entre {jacare['primeiro_ano']} e {jacare['ultimo_ano']}."),
    B("<b>2026:</b> com o conflito no Oriente Médio, os GPs do Bahrein e da Arábia Saudita "
      "foram cancelados, e o do Bahrein acabou disputado em Sepang, na Malásia."),
    S("", "Limitações"),
    P("Cada ponto é a localização aproximada informada pela API; a contagem inclui só o "
      f"Campeonato Mundial até {coleta}; no mapa-múndi os círculos próximos se sobrepõem, "
      "por isso o destaque da Europa."),
]


# ---------------------------------------------------------------------------
# página
# ---------------------------------------------------------------------------
LARG, ALT = landscape(A4)


def cabecalho(c, doc):
    c.saveState()
    c.setFillColor(VERMELHO)
    c.rect(10 * mm, ALT - 25 * mm, 1.6 * mm, 16 * mm, stroke=0, fill=1)
    c.setFont(F_EST_B, 8.5)
    c.drawString(14 * mm, ALT - 12.2 * mm, "FÓRMULA 1 · CAMPEONATO MUNDIAL · 1950–2026")
    c.setFillColor(PRETO)
    c.setFont(F_EST_B, 25)
    c.drawString(13.4 * mm, ALT - 22.6 * mm, "Onde a Fórmula 1 já correu")
    c.setFillColor(CINZA)
    c.setFont(F_TXT, 9)
    c.drawString(128 * mm, ALT - 17.2 * mm,
                 "Mapa temático · fonte dos dados, preparação e interpretação")
    c.drawString(128 * mm, ALT - 22.0 * mm,
                 "CSI803 Banco de Dados Geográficos · UFOP · 2026 · o mapa está na página 2")
    # rodapé
    c.setStrokeColor(PRETO)
    c.setLineWidth(0.6)
    c.line(10 * mm, 14 * mm, LARG - 10 * mm, 14 * mm)
    c.setFont(F_TXT, 6.8)
    c.setFillColor(CINZA)
    nomes = (", ".join(grupo[:-1]) + " e " + grupo[-1] if len(grupo) > 1
             else (grupo[0] if grupo else "[nomes do grupo]"))
    c.drawString(10 * mm, 9.6 * mm, f"Grupo: {nomes}")
    c.drawRightString(LARG - 10 * mm, 9.6 * mm,
                      f"Código, SQL do PostGIS, diagramas OMT-G e dados: {REPO}")
    c.restoreState()


def main():
    ENTREGA.mkdir(exist_ok=True)
    saida1 = ENTREGA / "pagina1_texto.pdf"
    doc = BaseDocTemplate(str(saida1), pagesize=(LARG, ALT), leftMargin=10 * mm,
                          rightMargin=10 * mm, topMargin=30 * mm, bottomMargin=17 * mm,
                          title="Onde a Fórmula 1 já correu – página 1",
                          author="CSI803 – UFOP")
    gutter = 7 * mm
    w = (LARG - 20 * mm - 2 * gutter) / 3
    h = ALT - 30 * mm - 17 * mm
    frames = [Frame(10 * mm + i * (w + gutter), 17 * mm, w, h, id=f"c{i}",
                    leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
              for i in range(3)]
    doc.addPageTemplates([PageTemplate(id="p1", frames=frames, onPage=cabecalho)])
    doc.build(historia)

    # junta página 1 + página 2
    escritor = PdfWriter()
    for arq in [saida1, ENTREGA / "pagina2_mapa.pdf"]:
        for pagina in PdfReader(str(arq)).pages:
            escritor.add_page(pagina)
    escritor.add_metadata({"/Title": "Onde a Fórmula 1 já correu – mapa temático",
                           "/Subject": "CSI803 Banco de Dados Geográficos – UFOP"})
    with open(ENTREGA / "mapa_f1.pdf", "wb") as f:
        escritor.write(f)
    n = len(PdfReader(str(ENTREGA / "mapa_f1.pdf")).pages)
    print(f"Gravados: {saida1} e {ENTREGA / 'mapa_f1.pdf'} ({n} páginas)")


if __name__ == "__main__":
    main()
