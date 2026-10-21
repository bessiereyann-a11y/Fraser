-- Vues sur les offres d'emploi Adzuna (même logique que France Travail, voir 02_emploi.sql).

-- La photo Adzuna la plus récente.
-- Piège : une même offre peut venir de plusieurs sites d'emploi ; pour compter sur plusieurs
-- jours, dédoublonne par offre_id (voir az_offres_uniques).
CREATE VIEW az_dernier_jour AS
SELECT * FROM az_offres
WHERE jour = (SELECT max(jour) FROM az_offres);

-- Chaque offre une seule fois sur tout l'historique : on garde sa photo la plus récente.
CREATE VIEW az_offres_uniques AS
SELECT * FROM az_offres
QUALIFY row_number() OVER (PARTITION BY offre_id ORDER BY jour DESC) = 1;
