# Da Europa para o mundo: onde a Fórmula 1 já correu

Mapa temático com os **78 circuitos** que receberam GPs do Campeonato Mundial de
Fórmula 1 de 1950 a 2026 (**1.172 corridas em 77 temporadas**). O tamanho do círculo
mostra quantos GPs cada circuito recebeu, e a cor mostra a década da estreia. O mapa
mostra a F1 nascendo na Europa e se espalhando pelo Oriente Médio, pela Ásia e pelas
Américas.

Trabalho de **CSI803 – Banco de Dados Geográficos (UFOP)**.

**Entrega:** [`entrega/mapa_f1.pdf`](entrega/mapa_f1.pdf). São 2 páginas em A4 paisagem:
a página 1 traz a fonte dos dados, a preparação e a interpretação; a página 2 traz o mapa.

![Mapa](entrega/pagina2_mapa.png)

## Fontes de dados

| Dado | Fonte | Licença |
|---|---|---|
| Circuitos e corridas | [API Jolpica-F1](https://api.jolpi.ca/ergast/f1/) (sucessora da Ergast F1 API), endpoints `/circuits` e `/races` | termos de uso da Jolpica (citar a fonte) |
| Países | [Natural Earth](https://www.naturalearthdata.com) `ne_50m_admin_0_countries` (1:50 milhões) | domínio público |

Coleta em **06/12/2026**, depois do GP de Abu Dhabi, que fechou a temporada 2026.

## Como reproduzir

Requisitos: Python 3.11+ e um PostgreSQL com PostGIS. O PostGIS pode vir do Docker, pelo
`docker-compose.yml`, ou de uma instalação local com pgAdmin e Stack Builder.

```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt

python scripts/coletar_f1.py        # 1. baixa a API -> dados/brutos/*.json (+ CSV/GPKG simples)
docker compose up -d                # 2. sobe o PostGIS na porta 5433 (ou use o seu, ver abaixo)
python scripts/carregar_postgis.py  # 3. cria o esquema f1, carrega e consulta -> mapa_f1.gpkg + estatisticas.json
python scripts/gerar_diagramas.py   # 4. diagramas OMT-G -> docs/img/
python scripts/gerar_mapa.py        # 5. página 2 (mapa) -> entrega/pagina2_mapa.pdf/.png
python scripts/gerar_pdf.py         # 6. página 1 + junção -> entrega/mapa_f1.pdf
```

- Para usar outro banco: `python scripts/carregar_postgis.py --dsn postgresql://usuario:senha@localhost:5432/banco`.
  Também dá para definir a variável `DATABASE_URL`.
- `python scripts/coletar_f1.py --offline` reprocessa os JSON já baixados. A data de corte
  é a data da coleta gravada nos JSON, então os números não mudam. Para usar outra data:
  `--corte AAAA-MM-DD`.
- Os nomes do grupo ficam em `grupo.txt`, um por linha, e aparecem nos créditos.
- A camada `dados/tratados/mapa_f1.gpkg` (camadas `circuito_gp`, `pais_gp` e
  `centro_decada`) abre direto no QGIS.

## Banco de dados geográfico

O modelo completo, com os diagramas OMT-G, o mapeamento conceitual-físico e as
restrições, está em [`docs/modelagem_omtg.md`](docs/modelagem_omtg.md).

| Arquivo | Conteúdo |
|---|---|
| `banco/01_esquema.sql` | esquema `f1`, tabelas `pais` (MultiPolygon), `circuito` (Point) e `corrida`, chaves, domínios, `CHECK (ST_IsValid)`, índices GiST |
| `banco/02_restricoes_espaciais.sql` | gatilho da restrição espacial "circuito **dentro de** país" (`ST_Covers` + tolerância de 25 km no litoral) |
| `banco/03_visoes.sql` | views das classes derivadas: corridas realizadas, `vw_circuito_gp`, `vw_pais_gp`, `vw_centro_decada` |
| `banco/04_consultas.sql` | consultas usadas no texto e no mapa (rodam também no pgAdmin) |

## Estrutura

```
mapa-f1/
├── banco/                 SQL do PostGIS (esquema, restrições, views, consultas)
├── dados/brutos/          respostas da API (JSON) + Natural Earth (zip)
├── dados/tratados/        circuitos_f1.csv/.gpkg, mapa_f1.gpkg, estatisticas.json
├── docs/                  modelagem OMT-G + diagramas (docs/img)
├── entrega/               pagina1_texto.pdf, pagina2_mapa.pdf/.png, mapa_f1.pdf
├── scripts/               coletar_f1, carregar_postgis, gerar_diagramas, gerar_mapa, gerar_pdf, estilo
├── docker-compose.yml     PostGIS local (opcional)
├── grupo.txt              nomes do grupo
└── requirements.txt
```

## Decisões

- **Indianápolis** entra: as 500 Milhas valeram pelo Mundial de 1950 a 1960. Somadas ao GP
  dos EUA de 2000 a 2007, dão 19 GPs.
- **Circuitos da mesma cidade** contam separado. Barcelona, por exemplo, tem Catalunya,
  Montjuïc e Pedralbes.
- **"Ativo"** quer dizer que o circuito está no calendário de 2026.
- **"Europa"** é o continente do Natural Earth, obtido pelo cruzamento espacial no PostGIS.
  Por esse critério, Turquia e Azerbaijão ficam na Ásia e a Rússia fica na Europa.
- **2026:** os GPs do Bahrein e da Arábia Saudita foram cancelados por causa do conflito no
  Oriente Médio. O GP do Bahrein foi disputado em Sepang, na Malásia, e a API registra essa
  corrida no circuito de Sepang.
- A identidade visual lembra a F1 (preto, vermelho e branco), mas **não usa o logotipo
  oficial**, que é marca registrada.
