-- Vues sur Hugging Face Daily Papers et sur le classement LMArena.

-- Chaque article mis en avant une seule fois : sa photo la plus récente (votes les plus à jour).
-- Piège : un article peut être mis en avant un jour, puis revenir dans la liste d'un autre jour.
CREATE VIEW hf_papiers_uniques AS
SELECT * FROM hf_papiers
QUALIFY row_number() OVER (PARTITION BY arxiv_id ORDER BY jour DESC) = 1;

-- La photo LMArena la plus récente.
-- Piège : une ligne = un modèle DANS une catégorie (« overall », « coding »...) :
-- filtre toujours sur une catégorie avant de classer.
CREATE VIEW lmarena_dernier_jour AS
SELECT * FROM lmarena
WHERE jour = (SELECT max(jour) FROM lmarena);
