"""Coleta os circuitos e as corridas da Fórmula 1 (1950 até hoje) na API Jolpica-F1
e gera uma camada de pontos com o número de GPs e a década do primeiro GP de cada circuito.

Saídas:
    dados/brutos/circuitos.json        resposta bruta da API (todos os circuitos)
    dados/brutos/corridas.json         resposta bruta da API (todas as corridas)
    dados/tratados/circuitos_f1.csv    uma linha por circuito, com os atributos
    dados/tratados/circuitos_f1.gpkg   mesma tabela como camada de pontos (EPSG:4326)

Uso (a partir da raiz do repositório):
    python scripts/coletar_f1.py              # baixa da API e processa
    python scripts/coletar_f1.py --offline    # só reprocessa os JSON já baixados

Data de corte: só contam as corridas com data <= data de corte. Por padrão, a data de
corte é a data da coleta gravada nos JSON (assim, reprocessar com --offline dá sempre os
mesmos números). Para usar outra data: --corte AAAA-MM-DD.
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests

API = "https://api.jolpi.ca/ergast/f1"
LIMITE = 100                      # máximo de registros por página da API
PAUSA = 0.5                       # segundos entre requisições (respeita o limite da API)

BRUTOS = Path("dados/brutos")
TRATADOS = Path("dados/tratados")
BRUTOS.mkdir(parents=True, exist_ok=True)
TRATADOS.mkdir(parents=True, exist_ok=True)


def baixar_tudo(endpoint, chave_tabela, chave_lista):
    """Baixa todas as páginas de um endpoint da API e devolve a lista completa."""
    itens, offset, total = [], 0, None
    while total is None or offset < total:
        url = f"{API}/{endpoint}.json?limit={LIMITE}&offset={offset}"
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        mr = resp.json()["MRData"]
        total = int(mr["total"])
        pagina = mr[chave_tabela][chave_lista]
        itens.extend(pagina)
        print(f"  {endpoint}: {len(itens)}/{total}")
        offset += LIMITE
        time.sleep(PAUSA)
    return itens


# ---------------------------------------------------------------------------
# 1. Coleta
# ---------------------------------------------------------------------------
arq_circ = BRUTOS / "circuitos.json"
arq_corr = BRUTOS / "corridas.json"

if "--offline" not in sys.argv:
    print("Baixando circuitos...")
    circuitos = baixar_tudo("circuits", "CircuitTable", "Circuits")
    print("Baixando corridas...")
    corridas = baixar_tudo("races", "RaceTable", "Races")
    meta = {"fonte": API, "data_coleta": date.today().isoformat()}
    arq_circ.write_text(json.dumps({"meta": meta, "dados": circuitos},
                                   ensure_ascii=False, indent=1), encoding="utf-8")
    arq_corr.write_text(json.dumps({"meta": meta, "dados": corridas},
                                   ensure_ascii=False, indent=1), encoding="utf-8")
else:
    print("Modo offline: usando os JSON já baixados")

circuitos = json.loads(arq_circ.read_text(encoding="utf-8"))["dados"]
json_corr = json.loads(arq_corr.read_text(encoding="utf-8"))
corridas = json_corr["dados"]

# Data de corte: a data da coleta (padrão) ou a informada com --corte AAAA-MM-DD
if "--corte" in sys.argv:
    DATA_CORTE = date.fromisoformat(sys.argv[sys.argv.index("--corte") + 1]).isoformat()
else:
    DATA_CORTE = json_corr["meta"]["data_coleta"]
print(f"Data de corte: {DATA_CORTE}")

# ---------------------------------------------------------------------------
# 2. Tabelas
# ---------------------------------------------------------------------------
df_circ = pd.DataFrame([{
    "circuit_id": c["circuitId"],
    "nome": c["circuitName"],
    "cidade": c["Location"]["locality"],
    "pais": c["Location"]["country"],
    "lat": float(c["Location"]["lat"]),
    "lon": float(c["Location"]["long"]),
} for c in circuitos])

df_corr = pd.DataFrame([{
    "temporada": int(r["season"]),
    "etapa": int(r["round"]),
    "gp": r["raceName"],
    "circuit_id": r["Circuit"]["circuitId"],
    "data": r["date"],
} for r in corridas])

print(f"\nCircuitos na API: {len(df_circ)}")
print(f"Corridas na API: {len(df_corr)} "
      f"({df_corr['temporada'].min()}–{df_corr['temporada'].max()})")

# Calendário da temporada mais recente (inclui corridas ainda não realizadas)
temporada_atual = df_corr["temporada"].max()
calendario_atual = set(df_corr.loc[df_corr["temporada"] == temporada_atual, "circuit_id"])

futuras = df_corr[df_corr["data"] > DATA_CORTE]
if len(futuras):
    print(f"Corridas ainda não realizadas em {DATA_CORTE} (descartadas): {len(futuras)}")
    print(futuras[["temporada", "etapa", "gp", "data"]].to_string(index=False))
df_corr = df_corr[df_corr["data"] <= DATA_CORTE]
print(f"Corridas realizadas até {DATA_CORTE}: {len(df_corr)}")

# ---------------------------------------------------------------------------
# 3. Atributos por circuito
# ---------------------------------------------------------------------------
agg = df_corr.groupby("circuit_id").agg(
    n_gps=("gp", "size"),
    primeiro_ano=("temporada", "min"),
    ultimo_ano=("temporada", "max"),
).reset_index()
agg["decada"] = (agg["primeiro_ano"] // 10 * 10).astype(int)
agg["decada_txt"] = agg["decada"].astype(str) + "s"
agg["ativo"] = agg["circuit_id"].isin(calendario_atual)  # no calendário atual

tab = df_circ.merge(agg, on="circuit_id", how="inner")
sem_corrida = set(df_circ["circuit_id"]) - set(agg["circuit_id"])
if sem_corrida:
    print(f"Circuitos sem corrida realizada (descartados): {sorted(sem_corrida)}")

tab = tab.sort_values("n_gps", ascending=False).reset_index(drop=True)

print(f"\nCircuitos no mapa: {len(tab)}")
print(f"Total de GPs: {tab['n_gps'].sum()}")
print(f"No calendário de {temporada_atual}: {int(tab['ativo'].sum())}")
print("\nTop 10 circuitos por número de GPs:")
print(tab[["nome", "pais", "n_gps", "primeiro_ano", "ultimo_ano"]]
      .head(10).to_string(index=False))
print("\nCircuitos por década do primeiro GP:")
print(tab["decada_txt"].value_counts().sort_index().to_string())

# ---------------------------------------------------------------------------
# 4. Gravação
# ---------------------------------------------------------------------------
colunas = ["circuit_id", "nome", "cidade", "pais", "lat", "lon", "n_gps",
           "primeiro_ano", "ultimo_ano", "decada", "decada_txt", "ativo"]
tab[colunas].to_csv(TRATADOS / "circuitos_f1.csv", index=False, encoding="utf-8")

gdf = gpd.GeoDataFrame(tab[colunas],
                       geometry=gpd.points_from_xy(tab["lon"], tab["lat"]),
                       crs="EPSG:4326")
gdf.to_file(TRATADOS / "circuitos_f1.gpkg", layer="circuitos_f1", driver="GPKG")

print(f"\nGravados: {TRATADOS / 'circuitos_f1.csv'} e {TRATADOS / 'circuitos_f1.gpkg'}")