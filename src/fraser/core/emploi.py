"""L'écran emploi : les offres IA et data en France, sans aucune interface.

Deux sources : France Travail (en veille tant que l'accès à l'API est fermé), et les offres
publiées par les labos et start-up IA eux-mêmes (`recrutement`, config/recruteurs.csv).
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


# Source -> (vue des offres du dernier jour, table du total des offres)
VUES = {
    "francetravail": ("ft_dernier_jour", "ft_volume"),
}


def resume(con: duckdb.DuckDBPyConnection, source: str = "francetravail") -> Resume | None:
    offres, volume = VUES[source]
    ligne = con.execute(
        f"""
        SELECT o.jour, count(*), any_value(v.total_offres)
        FROM {offres} o
        LEFT JOIN {volume} v USING (jour)
        GROUP BY o.jour
        """
    ).fetchone()
    return Resume(*ligne) if ligne else None


# Ce qu'on peut classer, pour chaque source : nom -> expression SQL sur la vue du dernier jour
REPARTITIONS = {
    "francetravail": {
        "metier": "rome_libelle",
        "region": "region",
        "contrat": "type_contrat",
        "experience": "experience_libelle",
        "mot_cle": "unnest(mots_cles)",
        "competence": "unnest(competences)",
    },
}


def repartition(
    con: duckdb.DuckDBPyConnection, par: str, n: int = 10, source: str = "francetravail"
) -> list[tuple]:
    """Les valeurs les plus fréquentes d'une colonne : [(valeur, nombre d'offres), ...]."""
    expression = REPARTITIONS[source][par]
    return con.execute(
        f"""
        SELECT valeur, count(DISTINCT offre_id) AS nb
        FROM (SELECT offre_id, {expression} AS valeur FROM {VUES[source][0]})
        WHERE valeur IS NOT NULL
        GROUP BY valeur
        ORDER BY nb DESC, valeur
        LIMIT ?
        """,
        [n],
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
