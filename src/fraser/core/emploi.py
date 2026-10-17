"""L'écran emploi : les offres IA et data en France, sans aucune interface.

Tout porte sur la dernière photo France Travail (les offres publiées la veille).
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
    ligne = con.execute(
        """
        SELECT o.jour, count(*), any_value(v.total_offres)
        FROM ft_dernier_jour o
        LEFT JOIN ft_volume v USING (jour)
        GROUP BY o.jour
        """
    ).fetchone()
    return Resume(*ligne) if ligne else None


# Ce qu'on peut classer : nom -> expression SQL sur ft_dernier_jour
REPARTITIONS = {
    "metier": "rome_libelle",
    "region": "region",
    "contrat": "type_contrat",
    "experience": "experience_libelle",
    "mot_cle": "unnest(mots_cles)",
    "competence": "unnest(competences)",
}


def repartition(con: duckdb.DuckDBPyConnection, par: str, n: int = 10) -> list[tuple]:
    """Les valeurs les plus fréquentes d'une colonne : [(valeur, nombre d'offres), ...]."""
    expression = REPARTITIONS[par]
    return con.execute(
        f"""
        SELECT valeur, count(DISTINCT offre_id) AS nb
        FROM (SELECT offre_id, {expression} AS valeur FROM ft_dernier_jour)
        WHERE valeur IS NOT NULL
        GROUP BY valeur
        ORDER BY nb DESC, valeur
        LIMIT ?
        """,
        [n],
    ).fetchall()
