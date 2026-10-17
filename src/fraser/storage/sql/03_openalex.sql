-- Vues sur OpenAlex : les pays et les labos derrière les articles arXiv.

-- Chaque article trouvé dans OpenAlex une seule fois (sa fiche la plus récente),
-- avec son jour d'annonce sur arXiv.
CREATE VIEW openalex_articles_uniques AS
SELECT o.*, a.jour_annonce
FROM openalex_articles o
LEFT JOIN (SELECT arxiv_id, min(jour_annonce) AS jour_annonce
           FROM arxiv_articles GROUP BY arxiv_id) a USING (arxiv_id)
WHERE o.trouve
QUALIFY row_number() OVER (PARTITION BY o.arxiv_id ORDER BY o.jour DESC) = 1;

-- Une ligne par article et par pays d'auteur (code ISO à 2 lettres : US, CN, FR...).
-- Piège : un article écrit entre la France et les États-Unis compte une fois pour chaque pays.
-- Piège : beaucoup d'articles récents n'ont encore aucune affiliation dans OpenAlex (pays vide).
CREATE VIEW openalex_pays AS
SELECT arxiv_id, jour_annonce, unnest(pays) AS pays
FROM openalex_articles_uniques;

-- Une ligne par article et par institution (université, labo d'entreprise...).
CREATE VIEW openalex_institutions AS
SELECT arxiv_id, jour_annonce, i.nom AS institution, i.pays, i.type, i.ror
FROM (SELECT arxiv_id, jour_annonce, unnest(institutions) AS i FROM openalex_articles_uniques);
