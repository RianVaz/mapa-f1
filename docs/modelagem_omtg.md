# Modelagem do banco de dados geográfico (OMT-G → PostGIS)

Segue a sequência vista nas aulas de CSI803: esquema conceitual OMT-G (diagramas de
classes, de transformação e de apresentação) → mapeamento conceitual-físico → esquema
físico no PostgreSQL/PostGIS, com as restrições de integridade.

## 1. Diagrama de Classes

![Diagrama de classes OMT-G](img/omtg_classes.png)

| Classe | Tipo OMT-G | Representação | Fonte |
|---|---|---|---|
| `PAÍS` | geo-objeto com geometria | polígono | Natural Earth `ne_50m_admin_0_countries` |
| `CIRCUITO` | geo-objeto com geometria | ponto | API Jolpica-F1 `/circuits` |
| `CORRIDA` | classe convencional | — | API Jolpica-F1 `/races` |

| Relacionamento | Tipo | Cardinalidade | Como fica no banco |
|---|---|---|---|
| CORRIDA *realizada em* CIRCUITO | associação simples | 1..* : 1 | chave estrangeira `corrida.circuit_id` |
| CIRCUITO *dentro de* PAÍS | relacionamento espacial | 0..* : 1 | chave estrangeira `circuito.adm0_a3` + gatilho com `ST_Covers` |

## 2. Diagrama de Transformação

![Diagrama de transformação OMT-G](img/omtg_transformacao.png)

As classes de contorno tracejado não são armazenadas: no banco elas são **views**
(`banco/03_visoes.sql`).

| Classe derivada | Operação | View |
|---|---|---|
| `CORRIDA_REALIZADA` | Seleção (análise espacial): `data <= data_corte` | `f1.vw_corrida_realizada` |
| `CIRCUITO_GP` | Agregação por circuito (n.º de GPs, 1º e último ano, década) + superposição ponto-polígono (continente) | `f1.vw_circuito_gp` |
| `PAÍS_GP` | Agregação dos circuitos por país (já recebeu GP?) | `f1.vw_pais_gp` |
| `CENTRO_DECADA` | Análise espacial: centro médio esférico das corridas de cada década | `f1.vw_centro_decada` |

## 3. Diagrama de Apresentação

![Diagrama de apresentação OMT-G](img/omtg_apresentacao.png)

- `CIRCUITO_GP` → **círculos proporcionais**: `Simbolizar(n_gps)` (área ∝ n.º de GPs,
  diâmetro máximo de 9 mm) e `Classificar(decada)` (rampa sequencial de 8 classes, do
  dourado `#e0a26f` ao bordô `#5c0d17`); contorno preto nos circuitos de 2026.
- `PAÍS_GP` → **mapa de fundo**: `Classificar(recebeu_gp)` em dois tons de cinza.
- Projeções: Equal Earth (EPSG:8857) no mapa-múndi; ETRS89-LAEA Europe (EPSG:3035) no
  destaque da Europa.

## 4. Mapeamento conceitual-físico (esquema `f1`)

Etapas aplicadas (aula "Mapeamento Conceitual-Físico"):

1. **Etapa 1 – classes:** cada classe vira uma tabela com chave primária e a representação
   simplificada OGC: `pais.geom geometry(MultiPolygon, 4326)`,
   `circuito.geom geometry(Point, 4326)`; `corrida` não tem geometria.
2. **Etapa 3 – associação 1:N:** a chave de `CIRCUITO` vai para `CORRIDA` (`circuit_id`).
3. **Relacionamento espacial:** chave estrangeira `circuito.adm0_a3` + restrição de
   integridade espacial implementada por gatilho.
4. **Etapa 9 – restrições:** ver a seção 5.

Como recomendado na aula de PostGIS, as tabelas ficam num **esquema próprio (`f1`)**,
separado do `public`, o que facilita backup e restauração. Os metadados das colunas
geométricas ficam em `geometry_columns` e os SRIDs em `spatial_ref_sys` (automático pelo
*typmod* `geometry(Tipo, SRID)`).

```
f1.coleta   (id PK, fonte, data_coleta, data_corte)                       -- tabela auxiliar
f1.pais     (adm0_a3 PK, nome, nome_pt, continente, geom MultiPolygon 4326)
f1.circuito (circuit_id PK, nome, cidade, pais_api, url, adm0_a3 FK→pais, geom Point 4326)
f1.corrida  (temporada, etapa) PK, nome_gp, data, circuit_id FK→circuito, url
```

Índices espaciais GiST em `pais.geom` e `circuito.geom`.

## 5. Restrições de integridade

| Tipo | Restrição | Onde |
|---|---|---|
| Chave / entidade | PKs em todas as tabelas (não nulas) | `01_esquema.sql` |
| Referencial | `corrida.circuit_id → circuito`, `circuito.adm0_a3 → pais` | `01_esquema.sql` |
| Domínio | `temporada >= 1950`, `etapa >= 1`, ano da `data` = `temporada`, continente numa lista fixa, coordenadas válidas | `01_esquema.sql` |
| Valor nulo | `NOT NULL` em nomes, datas e geometrias | `01_esquema.sql` |
| Espacial R10/R11 | polígonos simples / regiões poligonais válidas: `CHECK (ST_IsValid(geom))` | `01_esquema.sql` |
| Espacial (relacionamento) | CIRCUITO *dentro de* PAÍS: gatilho `trg_circuito_dentro_de_pais` (`ST_Covers`; tolerância de 25 km no litoral, com `ST_DWithin` em `geography`) | `02_restricoes_espaciais.sql` |

Na carga, 6 circuitos de litoral caíram até 4 km fora do contorno generalizado do Natural
Earth (George, Mônaco, Monsanto, Sochi, Montreal e Yeongam) e foram atribuídos ao país mais
próximo, com aviso. A consulta `verificacao_paises` confirma que os 78 circuitos ficaram no
país certo (as diferenças são só de grafia: "UK" × "United Kingdom" etc.).

## 6. Consultas

`banco/04_consultas.sql` reúne as consultas usadas no texto e no mapa (resumo, Europa,
por década, top 10, desde 2000, Brasil, por continente, por país, centro de gravidade,
distância média até Monza, verificação). O script `scripts/carregar_postgis.py` roda todas
e grava `dados/tratados/estatisticas.json`.
