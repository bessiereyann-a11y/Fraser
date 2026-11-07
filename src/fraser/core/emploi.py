"""L'écran emploi : les offres IA et data en France, sans aucune interface.

Deux sources : France Travail (seulement des totaux par métier, région, contrat..., voir
ft_comptes), et les offres publiées par les labos et start-up IA eux-mêmes (`recrutement`,
config/recruteurs.csv).
"""

from dataclasses import dataclass
from datetime import date

import duckdb


@dataclass(frozen=True)
class Resume:
    jour: date
    nb_offres_ia: int
    total_offres: int | None  # toutes les offres publiées sur la même période, IA ou pas

    @property
    def part_ia(self) -> float | None:
        if not self.total_offres:
            return None
        return self.nb_offres_ia / self.total_offres


def resume(con: duckdb.DuckDBPyConnection) -> Resume | None:
    """Le nombre d'offres IA et data de la dernière photo France Travail, et le total du jour."""
    ligne = con.execute(
        """
        SELECT c.jour, c.nb_offres, v.total_offres
        FROM ft_dernier_jour c
        LEFT JOIN ft_volume v USING (jour)
        WHERE c.dimension = 'tout'
        """
    ).fetchone()
    return Resume(*ligne) if ligne else None


# Ce qu'on peut classer : les dimensions de ft_comptes, plus les régions
REPARTITIONS = (
    "metier",
    "appellation",
    "region",
    "departement",
    "contrat",
    "experience",
    "secteur",
    "alternance",
    "competence",
    "mot_cle",
)


def repartition(con: duckdb.DuckDBPyConnection, par: str, n: int = 10) -> list[tuple]:
    """Les valeurs les plus fréquentes d'une dimension : [(valeur, nombre d'offres), ...]."""
    if par not in REPARTITIONS:
        raise ValueError(f"dimension inconnue : {par}")
    return con.execute(
        """
        SELECT valeur, nb_offres FROM ft_dernier_jour
        WHERE dimension = ?
        ORDER BY nb_offres DESC, valeur
        LIMIT ?
        """,
        [par, n],
    ).fetchall()


# --- Les offres des labos et start-up IA ---------------------------------------------------


@dataclass(frozen=True)
class ResumeRecrutement:
    jour: date
    nb_offres: int
    nb_entreprises: int
    nb_en_france: int
    nb_nouvelles_7j: int  # offres apparues dans nos photos depuis 7 jours (hors 1re photo)


def resume_recrutement(con: duckdb.DuckDBPyConnection) -> ResumeRecrutement | None:
    ligne = con.execute(
        """
        WITH premiere AS (SELECT min(jour) AS j FROM rec_offres)
        SELECT
            d.jour,
            count(*),
            count(DISTINCT d.entreprise),
            count(*) FILTER (WHERE d.en_france),
            (SELECT count(*) FROM rec_offres_uniques u, premiere
             WHERE u.premier_jour > premiere.j
               AND u.premier_jour > (SELECT max(jour) FROM rec_offres) - 7)
        FROM rec_dernier_jour d
        GROUP BY d.jour
        """
    ).fetchone()
    return ResumeRecrutement(*ligne) if ligne else None


def recrutement_par_entreprise(con: duckdb.DuckDBPyConnection, n: int = 10) -> list[tuple]:
    """Qui recrute le plus : [(entreprise, nb_offres, nb_en_france)]."""
    return con.execute(
        """
        SELECT entreprise, count(*) AS nb, count(*) FILTER (WHERE en_france)
        FROM rec_dernier_jour
        GROUP BY entreprise
        ORDER BY nb DESC, entreprise
        LIMIT ?
        """,
        [n],
    ).fetchall()


def competences_demandees(
    con: duckdb.DuckDBPyConnection, n: int = 15, en_france: bool = False
) -> list[tuple]:
    """Les compétences les plus citées dans les offres ouvertes : [(competence, nb, part)]."""
    return con.execute(
        """
        WITH o AS (SELECT * FROM rec_dernier_jour WHERE NOT ? OR en_france)
        SELECT c, count(*) AS nb, count(*) / (SELECT count(*) FROM o)
        FROM (SELECT unnest(competences) AS c FROM o)
        GROUP BY c
        ORDER BY nb DESC, c
        LIMIT ?
        """,
        [en_france, n],
    ).fetchall()


def entreprises_injoignables(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """Les entreprises de recruteurs.csv dont l'outil de recrutement n'a pas répondu
    à la dernière photo : [(entreprise, ats, identifiant, statut)]."""
    return con.execute(
        """
        SELECT entreprise, ats, identifiant, statut FROM rec_suivi
        WHERE jour = (SELECT max(jour) FROM rec_suivi) AND statut <> 'OK'
        ORDER BY entreprise
        """
    ).fetchall()
