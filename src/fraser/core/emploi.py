"""L'écran emploi : les offres IA et data en France, sans aucune interface.

Tout porte sur la dernière photo d'une source d'offres (les offres publiées la veille) :
France Travail (`francetravail`, en veille) ou Adzuna (`adzuna`).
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
    "adzuna": ("az_dernier_jour", "az_volume"),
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
    "adzuna": {
        "metier": "categorie",
        "region": "region",
        "contrat": "type_contrat",
        "mot_cle": "unnest(mots_cles)",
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
