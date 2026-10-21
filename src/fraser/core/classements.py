"""Le cerveau de la phase 0 : les classements de la course, sans aucune interface.

Toutes les fonctions prennent une connexion DuckDB et renvoient des données simples.
La ligne de commande, puis Streamlit, ne font que les afficher.
"""

from dataclasses import dataclass
from datetime import date

import duckdb


@dataclass(frozen=True)
class Progression:
    nom: str
    depuis: date
    jusqu_a: date
    valeur_debut: int
    valeur_fin: int

    @property
    def gain(self) -> int:
        return self.valeur_fin - self.valeur_debut


def podium_modeles(con: duckdb.DuckDBPyConnection, n: int = 10) -> list[tuple]:
    """Les modèles les plus en vogue sur Hugging Face dans la dernière photo."""
    return con.execute(
        """
        SELECT modele, tache, score_tendance, telechargements_30j, likes
        FROM hf_dernier_jour
        WHERE rang_tendance IS NOT NULL
        ORDER BY rang_tendance
        LIMIT ?
        """,
        [n],
    ).fetchall()


def labos(con: duckdb.DuckDBPyConnection, n: int = 10) -> list[tuple]:
    """Les labos dont les modèles sont les plus téléchargés (30 derniers jours)."""
    return con.execute(
        "SELECT auteur, nb_modeles, telechargements_30j FROM hf_labos "
        "ORDER BY telechargements_30j DESC NULLS LAST LIMIT ?",
        [n],
    ).fetchall()


# Mesures cumulatives suivies dans le temps : nom -> (table, clé, colonne)
MESURES = {
    "likes": ("hf_modeles", "modele", "likes"),
    "etoiles": ("github_depots", "depot", "etoiles"),
}


def progression(
    con: duckdb.DuckDBPyConnection, mesure: str, jours: int = 7, n: int = 10
) -> list[Progression]:
    """Le gain d'une mesure cumulative (likes, étoiles) entre une photo de référence et la dernière.

    La référence est la photo la plus récente datant d'au moins `jours` jours avant la dernière ;
    s'il n'y en a pas encore (historique trop court), on prend la plus ancienne disponible.
    """
    table, cle, colonne = MESURES[mesure]
    lignes = con.execute(
        f"""
        WITH bornes AS (
            SELECT
                max(jour) AS fin,
                coalesce(
                    max(jour) FILTER (WHERE jour <= (SELECT max(jour) FROM {table}) - ?::INTEGER),
                    min(jour)
                ) AS debut
            FROM {table}
        ),
        debut AS (SELECT {cle}, max({colonne}) AS v FROM {table}, bornes
                  WHERE jour = bornes.debut GROUP BY {cle}),
        fin AS (SELECT {cle}, max({colonne}) AS v FROM {table}, bornes
                WHERE jour = bornes.fin GROUP BY {cle})
        SELECT fin.{cle}, bornes.debut, bornes.fin, debut.v, fin.v
        FROM fin JOIN debut USING ({cle}), bornes
        WHERE bornes.debut < bornes.fin
        ORDER BY fin.v - debut.v DESC
        LIMIT ?
        """,
        [jours, n],
    ).fetchall()
    return [Progression(*ligne) for ligne in lignes]


def volume_arxiv(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """Le nombre de nouveaux articles IA par jour d'annonce et par catégorie."""
    return con.execute(
        """
        SELECT jour_annonce, categorie, nb_articles
        FROM arxiv_par_jour
        ORDER BY jour_annonce DESC, nb_articles DESC
        """
    ).fetchall()


def pays_qui_publient(con: duckdb.DuckDBPyConnection, jours: int = 30, n: int = 10) -> list[tuple]:
    """Les pays qui signent le plus d'articles IA sur les `jours` derniers jours d'annonce."""
    return con.execute(
        """
        SELECT pays, count(DISTINCT arxiv_id) AS nb_articles
        FROM openalex_pays
        WHERE jour_annonce > (SELECT max(jour_annonce) FROM openalex_pays) - ?::INTEGER
        GROUP BY pays
        ORDER BY nb_articles DESC, pays
        LIMIT ?
        """,
        [jours, n],
    ).fetchall()


def labos_qui_publient(con: duckdb.DuckDBPyConnection, jours: int = 30, n: int = 10) -> list[tuple]:
    """Les institutions qui signent le plus d'articles IA : [(nom, pays, type, nb_articles)]."""
    return con.execute(
        """
        SELECT institution, any_value(pays), any_value(type), count(DISTINCT arxiv_id) AS nb
        FROM openalex_institutions
        WHERE jour_annonce > (SELECT max(jour_annonce) FROM openalex_institutions) - ?::INTEGER
        GROUP BY institution
        ORDER BY nb DESC, institution
        LIMIT ?
        """,
        [jours, n],
    ).fetchall()


def labos_regroupes(
    con: duckdb.DuckDBPyConnection, n: int = 10, avec_reconditionneurs: bool = False
) -> list[tuple]:
    """Les labos d'origine (plusieurs comptes regroupés) les plus téléchargés sur 30 jours :
    [(labo, pays, genre, nb_comptes, telechargements_30j)]."""
    return con.execute(
        """
        SELECT labo, pays, genre, nb_comptes, telechargements_30j
        FROM hf_labos_regroupes
        WHERE ? OR genre <> 'reconditionneur'
        ORDER BY telechargements_30j DESC NULLS LAST, labo
        LIMIT ?
        """,
        [avec_reconditionneurs, n],
    ).fetchall()


def comptes_a_classer(con: duckdb.DuckDBPyConnection, n: int = 20) -> list[tuple]:
    """Les comptes absents de config/labos.csv, les plus téléchargés d'abord :
    [(compte, nb_modeles, telechargements_30j)]. C'est la liste à compléter à la main."""
    return con.execute(
        """
        SELECT auteur, count(*), sum(telechargements_30j) AS t
        FROM hf_modeles_labos
        WHERE genre = 'inconnu'
        GROUP BY auteur
        ORDER BY t DESC NULLS LAST, auteur
        LIMIT ?
        """,
        [n],
    ).fetchall()


def couverture_labos(con: duckdb.DuckDBPyConnection) -> float | None:
    """La part des téléchargements dont on connaît le labo (entre 0 et 1)."""
    return con.execute(
        "SELECT coalesce(sum(telechargements_30j) FILTER (WHERE genre <> 'inconnu'), 0) "
        "/ nullif(sum(telechargements_30j), 0) FROM hf_modeles_labos"
    ).fetchone()[0]


def papiers_populaires(con: duckdb.DuckDBPyConnection, jours: int = 7, n: int = 10) -> list[tuple]:
    """Les articles Daily Papers les plus votés sur les `jours` derniers jours :
    [(arxiv_id, titre, votes, jour_papiers)]."""
    return con.execute(
        """
        SELECT arxiv_id, titre, votes, jour_papiers
        FROM hf_papiers_uniques
        WHERE jour_papiers > (SELECT max(jour_papiers) FROM hf_papiers_uniques) - ?::INTEGER
        ORDER BY votes DESC NULLS LAST, arxiv_id
        LIMIT ?
        """,
        [jours, n],
    ).fetchall()


def arene(con: duckdb.DuckDBPyConnection, categorie: str, n: int = 10) -> list[tuple]:
    """Le haut du classement LMArena d'une catégorie :
    [(rang, modele, organisation, score, nb_votes, publie_le)]."""
    return con.execute(
        """
        SELECT rang, modele, organisation, score, nb_votes, publie_le
        FROM lmarena_dernier_jour
        WHERE categorie = ?
        ORDER BY score DESC NULLS LAST, modele
        LIMIT ?
        """,
        [categorie, n],
    ).fetchall()


def articles_par_semaine(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """Les nouveaux articles IA (sans doublon entre catégories) des deux dernières semaines
    glissantes : [(semaine, nb_articles)], la plus récente d'abord (0 = les 7 derniers jours)."""
    return con.execute(
        """
        WITH a AS (
            SELECT DISTINCT arxiv_id, jour_annonce FROM arxiv_articles
            WHERE type_annonce IN ('new', 'cross')
        )
        SELECT (max_j - jour_annonce) // 7 AS semaine, count(DISTINCT arxiv_id)
        FROM a, (SELECT max(jour_annonce) AS max_j FROM a)
        GROUP BY semaine
        HAVING semaine < 2
        ORDER BY semaine
        """
    ).fetchall()


def jours_photographies(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Combien de jours d'historique on a déjà pour chaque source."""
    return {
        t: con.execute(f"SELECT count(DISTINCT jour) FROM {t}").fetchone()[0]
        for t in ("hf_modeles", "hf_papiers", "arxiv_articles", "github_depots", "lmarena")
    }
