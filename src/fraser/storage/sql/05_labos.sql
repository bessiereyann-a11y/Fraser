-- Les labos regroupés : plusieurs comptes Hugging Face -> un seul labo d'origine.
-- La correspondance vit dans config/labos.csv (remplie à la main, à compléter au fil de l'eau).

-- Chaque modèle de la dernière photo avec son labo. Un compte absent de labos.csv garde son nom
-- de compte et le genre « inconnu » : c'est la liste à compléter (commande `fraser labos`).
CREATE VIEW hf_modeles_labos AS
SELECT
    m.*,
    coalesce(l.labo, m.auteur) AS labo,
    l.pays,
    coalesce(l.genre, 'inconnu') AS genre
FROM hf_dernier_jour m
LEFT JOIN labos l ON l.compte = m.auteur
WHERE m.auteur IS NOT NULL;

-- Le classement des labos d'origine.
-- Piège : les « reconditionneurs » (unsloth, bartowski...) republient les modèles des autres en
-- versions compressées. Ils sont gardés ici mais séparés par la colonne `genre`.
CREATE VIEW hf_labos_regroupes AS
SELECT
    labo,
    any_value(pays) AS pays,
    any_value(genre) AS genre,
    count(DISTINCT auteur) AS nb_comptes,
    count(*) AS nb_modeles,
    sum(telechargements_30j) AS telechargements_30j,
    sum(likes) AS likes
FROM hf_modeles_labos
WHERE genre <> 'test'
GROUP BY labo;
