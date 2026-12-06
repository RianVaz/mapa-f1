-- =============================================================================
-- 01_esquema.sql — Esquema físico (PostgreSQL + PostGIS)
-- Mapa temático "Onde a Fórmula 1 já correu" — CSI803 / UFOP
--
-- Derivado do esquema conceitual OMT-G (docs/modelagem_omtg.md), seguindo as
-- etapas de mapeamento conceitual-físico vistas em aula:
--   Etapa 1: cada classe vira uma tabela, com a representação geográfica
--            simplificada (PAIS -> MultiPolygon, CIRCUITO -> Point) e uma chave
--            primária; a classe convencional CORRIDA não tem geometria.
--   Etapa 3: associação 1:N "realizada em" (CORRIDA -> CIRCUITO) vira chave
--            estrangeira em CORRIDA.
--   Relacionamento espacial "dentro de" (CIRCUITO -> PAIS): chave estrangeira
--            + restrição de integridade espacial (gatilho em 02_restricoes...).
--   Etapa 9: restrições de integridade espaciais (R10/R11: polígonos válidos)
--            e convencionais (domínio, nulo, chave, referencial).
--
-- Como sugerido na aula de PostGIS, as tabelas ficam num esquema próprio (f1),
-- separado do esquema public (onde ficam as funções e metadados do PostGIS).
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;

DROP SCHEMA IF EXISTS f1 CASCADE;
CREATE SCHEMA f1;
COMMENT ON SCHEMA f1 IS 'Circuitos e corridas do Campeonato Mundial de Fórmula 1 (1950-2026)';

SET search_path = f1, public;

-- -----------------------------------------------------------------------------
-- COLETA (tabela auxiliar): de onde e quando os dados vieram e a data de corte
-- -----------------------------------------------------------------------------
CREATE TABLE f1.coleta (
    id          smallint    PRIMARY KEY DEFAULT 1 CHECK (id = 1),  -- linha única
    fonte       text        NOT NULL,
    data_coleta date        NOT NULL,
    data_corte  date        NOT NULL,
    CONSTRAINT coleta_corte_valido CHECK (data_corte <= data_coleta)
);
COMMENT ON TABLE f1.coleta IS 'Metadados da coleta: só contam as corridas com data <= data_corte';

-- -----------------------------------------------------------------------------
-- PAIS — geo-objeto com geometria (polígono). Fonte: Natural Earth 1:50 milhões
-- -----------------------------------------------------------------------------
CREATE TABLE f1.pais (
    adm0_a3     char(3)       PRIMARY KEY,                 -- código do Natural Earth
    nome        varchar(100)  NOT NULL,                    -- nome em inglês
    nome_pt     varchar(100)  NOT NULL,                    -- nome em português
    continente  varchar(30)   NOT NULL,
    geom        geometry(MultiPolygon, 4326) NOT NULL,
    CONSTRAINT pais_geom_valida CHECK (ST_IsValid(geom)),  -- R10/R11: polígonos simples e regiões poligonais
    CONSTRAINT pais_continente_dominio CHECK (continente IN
        ('Africa', 'Antarctica', 'Asia', 'Europe', 'North America',
         'Oceania', 'South America', 'Seven seas (open ocean)'))
);
CREATE INDEX pais_geom_gix ON f1.pais USING gist (geom);
COMMENT ON TABLE f1.pais IS 'Países (Natural Earth ne_50m_admin_0_countries, domínio público)';

-- -----------------------------------------------------------------------------
-- CIRCUITO — geo-objeto com geometria (ponto). Fonte: API Jolpica-F1 /circuits
-- -----------------------------------------------------------------------------
CREATE TABLE f1.circuito (
    circuit_id  varchar(40)   PRIMARY KEY,                 -- id da API
    nome        varchar(120)  NOT NULL,
    cidade      varchar(80),
    pais_api    varchar(60)   NOT NULL,                    -- país como escrito na API
    url         text,
    adm0_a3     char(3)       NOT NULL REFERENCES f1.pais (adm0_a3),  -- "dentro de" PAIS (preenchido pelo gatilho)
    geom        geometry(Point, 4326) NOT NULL,
    CONSTRAINT circuito_coord_validas
        CHECK (ST_X(geom) BETWEEN -180 AND 180 AND ST_Y(geom) BETWEEN -90 AND 90)
);
CREATE INDEX circuito_geom_gix ON f1.circuito USING gist (geom);
CREATE INDEX circuito_pais_idx ON f1.circuito (adm0_a3);
COMMENT ON TABLE f1.circuito IS 'Circuitos que já receberam GP do Mundial (API Jolpica-F1)';

-- -----------------------------------------------------------------------------
-- CORRIDA — classe convencional (sem geometria). Fonte: API Jolpica-F1 /races
-- Um mesmo circuito pode receber duas corridas na mesma temporada (ex.: 2020),
-- por isso NÃO existe unicidade em (temporada, circuit_id).
-- -----------------------------------------------------------------------------
CREATE TABLE f1.corrida (
    temporada   smallint      NOT NULL CHECK (temporada >= 1950),
    etapa       smallint      NOT NULL CHECK (etapa >= 1),
    nome_gp     varchar(80)   NOT NULL,
    data        date          NOT NULL,
    circuit_id  varchar(40)   NOT NULL REFERENCES f1.circuito (circuit_id),  -- "realizada em"
    url         text,
    PRIMARY KEY (temporada, etapa),
    CONSTRAINT corrida_data_na_temporada CHECK (EXTRACT(YEAR FROM data) = temporada)
);
CREATE INDEX corrida_circuito_idx ON f1.corrida (circuit_id);
COMMENT ON TABLE f1.corrida IS 'GPs do Campeonato Mundial, inclusive os ainda não realizados na data da coleta';
