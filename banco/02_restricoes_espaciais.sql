-- =============================================================================
-- 02_restricoes_espaciais.sql — Restrição de integridade do relacionamento
-- espacial "dentro de" entre CIRCUITO (ponto) e PAIS (polígono).
--
-- Regra: todo circuito precisa estar dentro de um país. O gatilho descobre o
-- país pela geometria (ST_Covers) e grava a chave estrangeira adm0_a3.
--
-- Tolerância: a base do Natural Earth é de pequena escala (1:50 milhões), com o
-- litoral generalizado. Circuitos de rua à beira-mar (Mônaco, Marina Bay,
-- Baku, Jeddah...) podem cair alguns metros ou quilômetros "no mar". Nesses
-- casos vale o país mais próximo, desde que a até 25 km (relacionamento
-- "próximo", com distância calculada no elipsoide com o tipo geography).
-- Fora disso, a inserção é rejeitada.
-- =============================================================================

SET search_path = f1, public;

CREATE OR REPLACE FUNCTION f1.fn_circuito_dentro_de_pais()
RETURNS trigger
LANGUAGE plpgsql AS
$$
DECLARE
    v_pais      char(3);
    v_dist_m    double precision;
BEGIN
    -- 1) Relacionamento "dentro de": o polígono do país cobre o ponto
    SELECT p.adm0_a3
      INTO v_pais
      FROM f1.pais p
     WHERE ST_Covers(p.geom, NEW.geom)
     LIMIT 1;

    -- 2) Tolerância para o litoral generalizado: país mais próximo até 25 km
    IF v_pais IS NULL THEN
        SELECT p.adm0_a3, ST_Distance(p.geom::geography, NEW.geom::geography)
          INTO v_pais, v_dist_m
          FROM f1.pais p
         WHERE ST_DWithin(p.geom::geography, NEW.geom::geography, 25000)
         ORDER BY 2
         LIMIT 1;

        IF v_pais IS NULL THEN
            RAISE EXCEPTION 'Circuito % (%): ponto fora de qualquer país (tolerância de 25 km)',
                NEW.circuit_id, ST_AsText(NEW.geom);
        END IF;

        RAISE NOTICE 'Circuito % fora do contorno generalizado; atribuído a % (a % m)',
            NEW.circuit_id, v_pais, round(v_dist_m::numeric);
    END IF;

    -- 3) Se o país foi informado, ele precisa bater com a geometria
    IF NEW.adm0_a3 IS NOT NULL AND NEW.adm0_a3 <> v_pais THEN
        RAISE EXCEPTION 'Circuito %: informado em %, mas a geometria está em %',
            NEW.circuit_id, NEW.adm0_a3, v_pais;
    END IF;

    NEW.adm0_a3 := v_pais;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_circuito_dentro_de_pais
    BEFORE INSERT OR UPDATE OF geom, adm0_a3 ON f1.circuito
    FOR EACH ROW EXECUTE FUNCTION f1.fn_circuito_dentro_de_pais();

COMMENT ON FUNCTION f1.fn_circuito_dentro_de_pais() IS
    'Restrição de integridade espacial: CIRCUITO "dentro de" PAIS (com tolerância de 25 km no litoral)';
