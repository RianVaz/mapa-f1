-- =============================================================================
-- 03_visoes.sql — Classes derivadas do Diagrama de Transformação (OMT-G).
-- Ficam como VIEWs (contorno tracejado no diagrama = não materializadas):
-- são recalculadas a cada consulta a partir das tabelas base.
-- =============================================================================

SET search_path = f1, public;

-- Seleção (análise espacial): só as corridas já realizadas na data de corte
CREATE OR REPLACE VIEW f1.vw_corrida_realizada AS
SELECT c.*
  FROM f1.corrida c
 CROSS JOIN f1.coleta k
 WHERE c.data <= k.data_corte;

-- CIRCUITO_GP: agregação das corridas por circuito + continente do país
-- (o continente vem do relacionamento espacial "dentro de" PAIS)
CREATE OR REPLACE VIEW f1.vw_circuito_gp AS
WITH agg AS (
    SELECT circuit_id,
           count(*)::int       AS n_gps,
           min(temporada)::int AS primeiro_ano,
           max(temporada)::int AS ultimo_ano
      FROM f1.vw_corrida_realizada
     GROUP BY circuit_id
), calendario_atual AS (       -- "ativo" = no calendário da temporada mais recente
    SELECT DISTINCT circuit_id
      FROM f1.corrida
     WHERE temporada = (SELECT max(temporada) FROM f1.corrida)
)
SELECT ci.circuit_id,
       ci.nome,
       ci.cidade,
       ci.pais_api                              AS pais,
       p.nome_pt                                AS pais_pt,
       p.adm0_a3,
       p.continente,
       CASE p.continente
            WHEN 'Europe'        THEN 'Europa'
            WHEN 'Asia'          THEN 'Ásia'
            WHEN 'North America' THEN 'América do Norte'
            WHEN 'South America' THEN 'América do Sul'
            WHEN 'Africa'        THEN 'África'
            WHEN 'Oceania'       THEN 'Oceania'
            ELSE p.continente END               AS continente_pt,
       (p.continente = 'Europe')                AS europa,
       a.n_gps,
       a.primeiro_ano,
       a.ultimo_ano,
       (a.primeiro_ano / 10 * 10)               AS decada,
       (a.primeiro_ano / 10 * 10)::text || 's'  AS decada_txt,
       (ca.circuit_id IS NOT NULL)              AS ativo,
       ST_Y(ci.geom)                            AS lat,
       ST_X(ci.geom)                            AS lon,
       ci.geom
  FROM f1.circuito ci
  JOIN agg a        USING (circuit_id)
  JOIN f1.pais p    USING (adm0_a3)
  LEFT JOIN calendario_atual ca USING (circuit_id);

-- PAIS_GP: países que já receberam GP (fundo do mapa em outro tom)
CREATE OR REPLACE VIEW f1.vw_pais_gp AS
SELECT p.adm0_a3,
       p.nome_pt,
       p.continente,
       count(g.circuit_id)::int           AS n_circuitos,
       coalesce(sum(g.n_gps), 0)::int     AS n_gps,
       min(g.primeiro_ano)                AS primeiro_ano,
       (count(g.circuit_id) > 0)          AS recebeu_gp,
       p.geom
  FROM f1.pais p
  LEFT JOIN f1.vw_circuito_gp g USING (adm0_a3)
 GROUP BY p.adm0_a3, p.nome_pt, p.continente, p.geom;

-- CENTRO_DECADA: "centro de gravidade" dos GPs disputados em cada década.
-- Média dos vetores 3D (x, y, z) dos pontos na esfera, um por corrida, e volta
-- para latitude/longitude (média esférica, válida para pontos no mundo todo).
CREATE OR REPLACE VIEW f1.vw_centro_decada AS
WITH r AS (
    SELECT (cr.temporada / 10 * 10)   AS decada,
           radians(ST_Y(c.geom))      AS lat,
           radians(ST_X(c.geom))      AS lon
      FROM f1.vw_corrida_realizada cr
      JOIN f1.circuito c USING (circuit_id)
), v AS (
    SELECT decada,
           count(*)::int              AS n_gps,
           avg(cos(lat) * cos(lon))   AS x,
           avg(cos(lat) * sin(lon))   AS y,
           avg(sin(lat))              AS z
      FROM r
     GROUP BY decada
)
SELECT decada,
       decada::text || 's'            AS decada_txt,
       n_gps,
       ST_SetSRID(ST_MakePoint(degrees(atan2(y, x)),
                               degrees(atan2(z, sqrt(x * x + y * y)))), 4326)::geometry(Point, 4326) AS geom
  FROM v;
