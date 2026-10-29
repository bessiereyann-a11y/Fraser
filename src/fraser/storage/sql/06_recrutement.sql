-- Vues sur les offres publiées par les labos et start-up IA (config/recruteurs.csv).

-- La photo la plus récente : les offres ouvertes ce jour-là.
CREATE VIEW rec_dernier_jour AS
SELECT * FROM rec_offres
WHERE jour = (SELECT max(jour) FROM rec_offres);

-- Chaque offre une seule fois, avec le premier et le dernier jour où on l'a vue.
-- Piège : `publie_le` est la date donnée par l'entreprise ; certaines la remettent à jour
-- quand elles republient l'offre. `premier_jour` (notre première photo) est plus fiable,
-- mais vaut la date de la première collecte pour toutes les offres déjà ouvertes ce jour-là.
CREATE VIEW rec_offres_uniques AS
SELECT
    entreprise,
    offre_id,
    any_value(intitule ORDER BY jour DESC) AS intitule,
    any_value(equipe ORDER BY jour DESC) AS equipe,
    any_value(lieu ORDER BY jour DESC) AS lieu,
    bool_or(en_france) AS en_france,
    any_value(competences ORDER BY jour DESC) AS competences,
    min(jour) AS premier_jour,
    max(jour) AS dernier_jour
FROM rec_offres
GROUP BY entreprise, offre_id;
