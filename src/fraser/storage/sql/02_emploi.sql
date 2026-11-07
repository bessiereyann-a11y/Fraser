-- Vues sur les offres d'emploi France Travail.
-- Accord France Travail : on ne garde que des totaux (ft_comptes), jamais les offres elles-mêmes.

-- Les totaux par région, recalculés à partir des départements (une offre n'a qu'un département).
CREATE VIEW ft_comptes_regions AS
SELECT c.jour, 'region' AS dimension, r.region AS valeur, sum(c.nb_offres) AS nb_offres
FROM ft_comptes c
JOIN departements_regions r ON r.departement = c.valeur
WHERE c.dimension = 'departement'
GROUP BY c.jour, r.region;

-- Les totaux de la photo la plus récente, régions comprises.
CREATE VIEW ft_dernier_jour AS
SELECT * FROM (SELECT * FROM ft_comptes UNION ALL BY NAME SELECT * FROM ft_comptes_regions)
WHERE jour = (SELECT max(jour) FROM ft_comptes);
