-- Vues de base, au-dessus des photos. Chaque vue est commentée : c'est aussi de la documentation.

-- La photo Hugging Face la plus récente
CREATE VIEW hf_dernier_jour AS
SELECT * FROM hf_modeles
WHERE jour = (SELECT max(jour) FROM hf_modeles);

-- Les labos (préfixe de l'identifiant du modèle) dans la dernière photo.
-- Piège : un même labo peut publier sous plusieurs comptes (ex. « meta-llama » et « facebook »).
CREATE VIEW hf_labos AS
SELECT
    auteur,
    count(*) AS nb_modeles,
    sum(telechargements_30j) AS telechargements_30j,
    sum(likes) AS likes
FROM hf_dernier_jour
WHERE auteur IS NOT NULL
GROUP BY auteur;

-- Le nombre d'articles IA soumis chaque jour, par catégorie principale.
-- Piège : un article peut être photographié deux fois si la collecte est relancée ; on dédoublonne.
CREATE VIEW arxiv_par_jour AS
SELECT
    jour_soumission,
    categorie_principale,
    count(DISTINCT arxiv_id) AS nb_articles
FROM arxiv_articles
GROUP BY jour_soumission, categorie_principale;

-- La photo GitHub la plus récente
CREATE VIEW github_dernier_jour AS
SELECT * FROM github_depots
WHERE jour = (SELECT max(jour) FROM github_depots);
