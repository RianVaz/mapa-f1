"""Cria o banco de dados geográfico no PostgreSQL/PostGIS e carrega os dados.

Etapas:
  1. Roda banco/01_esquema.sql, 02_restricoes_espaciais.sql e 03_visoes.sql
     (esquema f1, tabelas, restrições, gatilho espacial e views).
  2. Carrega PAIS (Natural Earth), CIRCUITO e CORRIDA (JSON brutos da API).
     O país de cada circuito é descoberto pelo próprio banco (gatilho espacial).
  3. Roda as consultas de banco/04_consultas.sql e grava o resultado em
     dados/tratados/estatisticas.json (números usados no texto e no mapa).
  4. Exporta as views para dados/tratados/mapa_f1.gpkg (camadas circuito_gp,
     pais_gp e centro_decada), que alimentam o mapa e podem ser abertas no QGIS.

Conexão (nesta ordem): --dsn <url>, variável DATABASE_URL ou o padrão abaixo,
que é o banco do docker-compose.yml do repositório.

Uso (a partir da raiz do repositório):
    docker compose up -d
    python scripts/carregar_postgis.py
    python scripts/carregar_postgis.py --dsn postgresql://usuario:senha@localhost:5432/meubanco
"""
import json
import os
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import geopandas as gpd
import pandas as pd
import psycopg
import shapely

DSN_PADRAO = "postgresql://postgres:postgres@localhost:5433/mapa_f1"
BANCO = Path("banco")
BRUTOS = Path("dados/brutos")
TRATADOS = Path("dados/tratados")
GPKG = TRATADOS / "mapa_f1.gpkg"
ESTATISTICAS = TRATADOS / "estatisticas.json"

# O NAME_PT do Natural Earth segue a grafia de Portugal em alguns nomes
NOMES_PT_BR = {"MCO": "Mônaco", "NLD": "Holanda", "KOR": "Coreia do Sul"}


def ler_args():
    dsn = os.environ.get("DATABASE_URL", DSN_PADRAO)
    if "--dsn" in sys.argv:
        dsn = sys.argv[sys.argv.index("--dsn") + 1]
    corte = None
    if "--corte" in sys.argv:
        corte = date.fromisoformat(sys.argv[sys.argv.index("--corte") + 1])
    return dsn, corte


def rodar_sql(conn, arquivo):
    print(f"  executando {arquivo}")
    conn.execute(arquivo.read_text(encoding="utf-8"))


def carregar_paises(conn):
    paises = gpd.read_file(f"zip://{BRUTOS / 'ne_50m_admin_0_countries.zip'}")
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO f1.pais (adm0_a3, nome, nome_pt, continente, geom)
               VALUES (%s, %s, %s, %s,
                       ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_GeomFromWKB(%s, 4326)), 3)))""",
            [(r.ADM0_A3, r.NAME, NOMES_PT_BR.get(r.ADM0_A3, r.NAME_PT or r.NAME),
              r.CONTINENT, shapely.to_wkb(r.geometry))
             for r in paises.itertuples()])
    print(f"  países: {len(paises)}")


def carregar_circuitos_e_corridas(conn, corte):
    j_circ = json.loads((BRUTOS / "circuitos.json").read_text(encoding="utf-8"))
    j_corr = json.loads((BRUTOS / "corridas.json").read_text(encoding="utf-8"))
    meta = j_corr["meta"]
    data_coleta = date.fromisoformat(meta["data_coleta"])
    data_corte = corte or data_coleta

    conn.execute("INSERT INTO f1.coleta (fonte, data_coleta, data_corte) VALUES (%s, %s, %s)",
                 (meta["fonte"], data_coleta, data_corte))

    avisos = []
    conn.add_notice_handler(lambda n: avisos.append(n.message_primary))
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO f1.circuito (circuit_id, nome, cidade, pais_api, url, geom)
               VALUES (%s, %s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))""",
            [(c["circuitId"], c["circuitName"], c["Location"]["locality"],
              c["Location"]["country"], c.get("url"),
              float(c["Location"]["long"]), float(c["Location"]["lat"]))
             for c in j_circ["dados"]])
        cur.executemany(
            """INSERT INTO f1.corrida (temporada, etapa, nome_gp, data, circuit_id, url)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [(int(r["season"]), int(r["round"]), r["raceName"], r["date"],
              r["Circuit"]["circuitId"], r.get("url"))
             for r in j_corr["dados"]])
    print(f"  circuitos: {len(j_circ['dados'])} · corridas: {len(j_corr['dados'])} "
          f"· data de corte: {data_corte}")
    for a in avisos:
        print(f"    aviso do gatilho: {a}")


def para_json(v):
    if isinstance(v, Decimal):
        return float(v) if v % 1 else int(v)
    if isinstance(v, date):
        return v.isoformat()
    return v


def rodar_consultas(conn):
    texto = (BANCO / "04_consultas.sql").read_text(encoding="utf-8")
    blocos = re.split(r"^-- nome: (\w+)\s*$", texto, flags=re.MULTILINE)[1:]
    resultado = {}
    for nome, sql in zip(blocos[::2], blocos[1::2]):
        cur = conn.execute(sql)
        colunas = [d.name for d in cur.description]
        resultado[nome] = [{c: para_json(v) for c, v in zip(colunas, linha)}
                           for linha in cur.fetchall()]
    ESTATISTICAS.write_text(json.dumps(resultado, ensure_ascii=False, indent=1),
                            encoding="utf-8")
    print(f"  {len(resultado)} consultas gravadas em {ESTATISTICAS}")
    return resultado


def exportar_view(conn, view, camada):
    cur = conn.execute(f"SELECT *, ST_AsBinary(geom) AS wkb FROM f1.{view}")
    colunas = [d.name for d in cur.description]
    df = pd.DataFrame(cur.fetchall(), columns=colunas).drop(columns="geom")
    geom = shapely.from_wkb(df.pop("wkb").map(bytes))
    gdf = gpd.GeoDataFrame(df.map(para_json), geometry=geom, crs="EPSG:4326")
    gdf.to_file(GPKG, layer=camada, driver="GPKG")
    print(f"  {camada}: {len(gdf)} feições")


def main():
    dsn, corte = ler_args()
    TRATADOS.mkdir(parents=True, exist_ok=True)
    print(f"Conectando em {re.sub(r':[^:@/]+@', ':***@', dsn)}")
    with psycopg.connect(dsn) as conn:
        print("1. Esquema, restrições e views")
        for arq in ["01_esquema.sql", "02_restricoes_espaciais.sql", "03_visoes.sql"]:
            rodar_sql(conn, BANCO / arq)
        print("2. Carga dos dados")
        carregar_paises(conn)
        carregar_circuitos_e_corridas(conn, corte)
        conn.commit()
        print("3. Consultas")
        est = rodar_consultas(conn)
        print("4. Exportação das camadas")
        if GPKG.exists():
            GPKG.unlink()
        exportar_view(conn, "vw_circuito_gp", "circuito_gp")
        exportar_view(conn, "vw_pais_gp", "pais_gp")
        exportar_view(conn, "vw_centro_decada", "centro_decada")

    r = est["resumo"][0]
    e = est["europa"][0]
    print(f"\nResumo: {r['circuitos']} circuitos, {r['gps']} GPs, {r['paises']} países, "
          f"{r['temporadas']} temporadas (corte {r['data_corte']})")
    print(f"Europa: {e['circuitos_europa']} circuitos e {e['gps_europa']} GPs "
          f"({e['pct_gps_europa']}%)")


if __name__ == "__main__":
    main()
