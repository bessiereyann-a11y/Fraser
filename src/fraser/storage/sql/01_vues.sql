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

-- Le nombre de nouveaux articles IA annoncés chaque jour, par catégorie.
-- On garde « new » (nouvel article) et « cross » (article d'un autre domaine classé aussi en IA) ;
-- « replace » est une nouvelle version d'un article déjà paru : ce n'est pas une nouveauté.
-- Piège : un article a plusieurs catégories, il compte donc dans chacune d'elles.
CREATE VIEW arxiv_par_jour AS
SELECT
    jour_annonce,
    categorie,
    count(DISTINCT arxiv_id) AS nb_articles
FROM (SELECT jour_annonce, arxiv_id, unnest(categories) AS categorie
      FROM arxiv_articles WHERE type_annonce IN ('new', 'cross'))
GROUP BY jour_annonce, categorie;

-- La photo GitHub la plus récente
CREATE VIEW github_dernier_jour AS
SELECT * FROM github_depots
WHERE jour = (SELECT max(jour) FROM github_depots);
