-- =============================================================================
-- 04_consultas.sql — Consultas usadas no texto e no mapa.
-- Cada consulta começa com "-- nome: <nome>". O script carregar_postgis.py roda
-- todas e grava o resultado em dados/tratados/estatisticas.json.
-- Também podem ser rodadas uma a uma no pgAdmin / DBeaver.
-- =============================================================================

-- nome: resumo
SELECT (SELECT data_corte FROM f1.coleta)                       AS data_corte,
       (SELECT data_coleta FROM f1.coleta)                      AS data_coleta,
       count(*)                                                 AS circuitos,
       sum(n_gps)                                               AS gps,
       count(DISTINCT adm0_a3)                                  AS paises,
       (SELECT count(DISTINCT temporada) FROM f1.vw_corrida_realizada) AS temporadas,
       sum(ativo::int)                                          AS circuitos_ativos,
       min(n_gps) AS n_gps_min, max(n_gps) AS n_gps_max,
       round(avg(n_gps), 1)                                     AS n_gps_media,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY n_gps)       AS n_gps_mediana
  FROM f1.vw_circuito_gp;

-- nome: europa
SELECT count(*) FILTER (WHERE europa)                           AS circuitos_europa,
       count(*)                                                 AS circuitos_total,
       sum(n_gps) FILTER (WHERE europa)                         AS gps_europa,
       sum(n_gps)                                               AS gps_total,
       round(100.0 * sum(n_gps) FILTER (WHERE europa) / sum(n_gps), 1) AS pct_gps_europa
  FROM f1.vw_circuito_gp;

-- nome: por_decada
SELECT decada,
       count(*)                              AS circuitos_novos,
       count(*) FILTER (WHERE europa)        AS na_europa,
       count(*) FILTER (WHERE NOT europa)    AS fora_europa,
       sum(n_gps)                            AS gps_desses_circuitos
  FROM f1.vw_circuito_gp
 GROUP BY decada
 ORDER BY decada;

-- nome: gps_por_decada
-- GPs disputados em cada década, dentro e fora da Europa (participação europeia)
SELECT (r.temporada / 10 * 10)                                   AS decada,
       count(*)                                                  AS gps,
       count(*) FILTER (WHERE p.continente = 'Europe')           AS gps_europa,
       round(100.0 * count(*) FILTER (WHERE p.continente = 'Europe') / count(*), 1) AS pct_europa
  FROM f1.vw_corrida_realizada r
  JOIN f1.circuito c USING (circuit_id)
  JOIN f1.pais p     USING (adm0_a3)
 GROUP BY 1
 ORDER BY 1;

-- nome: top10
SELECT nome, cidade, pais_pt, n_gps, primeiro_ano, ultimo_ano
  FROM f1.vw_circuito_gp
 ORDER BY n_gps DESC, primeiro_ano
 LIMIT 10;

-- nome: novos_desde_2000
SELECT nome, cidade, pais_pt, continente_pt, primeiro_ano, n_gps, europa
  FROM f1.vw_circuito_gp
 WHERE primeiro_ano >= 2000
 ORDER BY primeiro_ano, nome;

-- nome: brasil
SELECT nome, cidade, n_gps, primeiro_ano, ultimo_ano, ativo
  FROM f1.vw_circuito_gp
 WHERE adm0_a3 = 'BRA'
 ORDER BY n_gps DESC;

-- nome: ranking_interlagos
SELECT posicao FROM (
    SELECT circuit_id, rank() OVER (ORDER BY n_gps DESC) AS posicao
      FROM f1.vw_circuito_gp) t
 WHERE circuit_id = 'interlagos';

-- nome: por_continente
SELECT continente_pt,
       count(*)    AS circuitos,
       sum(n_gps)  AS gps,
       min(primeiro_ano) AS primeiro_gp
  FROM f1.vw_circuito_gp
 GROUP BY continente_pt
 ORDER BY gps DESC;

-- nome: por_pais
SELECT nome_pt, n_circuitos, n_gps, primeiro_ano
  FROM f1.vw_pais_gp
 WHERE recebeu_gp
 ORDER BY n_gps DESC, nome_pt;

-- nome: centro_decada
-- Deslocamento do "centro de gravidade" dos GPs em relação aos anos 1950 (km)
SELECT d.decada,
       d.n_gps,
       round(ST_Y(d.geom)::numeric, 2) AS lat,
       round(ST_X(d.geom)::numeric, 2) AS lon,
       round((ST_Distance(d.geom::geography, b.geom::geography) / 1000)::numeric) AS km_desde_1950s
  FROM f1.vw_centro_decada d
 CROSS JOIN (SELECT geom FROM f1.vw_centro_decada WHERE decada = 1950) b
 ORDER BY d.decada;

-- nome: distancia_media_europa
-- Distância média (km) dos circuitos estreantes de cada década até Monza,
-- o circuito com mais GPs: mostra a F1 "se afastando" do berço europeu
SELECT g.decada,
       round(avg(ST_Distance(g.geom::geography, m.geom::geography)) / 1000) AS km_medio_ate_monza
  FROM f1.vw_circuito_gp g
 CROSS JOIN (SELECT geom FROM f1.circuito WHERE circuit_id = 'monza') m
 GROUP BY g.decada
 ORDER BY g.decada;

-- nome: verificacao_paises
-- Controle de qualidade: país da API x país encontrado pela geometria
SELECT c.circuit_id, c.pais_api, p.nome AS pais_geometria
  FROM f1.circuito c
  JOIN f1.pais p USING (adm0_a3)
 ORDER BY c.pais_api, c.circuit_id;
