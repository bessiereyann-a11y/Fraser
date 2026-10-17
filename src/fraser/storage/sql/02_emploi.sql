-- Vues sur les offres d'emploi France Travail.

-- La photo France Travail la plus récente, avec la région de chaque offre.
-- Piège : une offre peut être republiée et réapparaître dans une photo suivante. Pour compter
-- sur plusieurs jours, dédoublonne par offre_id (voir ft_offres_uniques).
CREATE VIEW ft_dernier_jour AS
SELECT o.*, r.region
FROM ft_offres o
LEFT JOIN departements_regions r USING (departement)
WHERE o.jour = (SELECT max(jour) FROM ft_offres);

-- Chaque offre une seule fois sur tout l'historique : on garde sa photo la plus récente.
CREATE VIEW ft_offres_uniques AS
SELECT o.*, r.region
FROM ft_offres o
LEFT JOIN departements_regions r USING (departement)
QUALIFY row_number() OVER (PARTITION BY o.offre_id ORDER BY o.jour DESC) = 1;
