"""Base DuckDB : des vues SQL directement posées sur les photos quotidiennes.

Pas de fichier de base à reconstruire : DuckDB lit les .jsonl.gz à la volée.
Une source sans aucune photo donne une table vide (même colonnes), pour que le SQL marche toujours.
"""

from pathlib import Path

import duckdb

DOSSIER_SQL = Path(__file__).parent / "sql"
# Table de correspondance fixe (pas une photo) : département -> région
FICHIER_REGIONS = Path(__file__).resolve().parents[3] / "config" / "departements_regions.csv"

# Nom de la table SQL -> (dossier de photos, colonnes et types)
TABLES: dict[str, tuple[str, dict[str, str]]] = {
    "hf_modeles": (
        "huggingface",
        {
            "jour": "DATE",
            "modele": "VARCHAR",
            "auteur": "VARCHAR",
            "telechargements_30j": "BIGINT",
            "likes": "BIGINT",
            "score_tendance": "DOUBLE",
            "tache": "VARCHAR",
            "bibliotheque": "VARCHAR",
            "cree_le": "TIMESTAMPTZ",
            "rang_tendance": "INTEGER",
            "rang_telechargements": "INTEGER",
        },
    ),
    "arxiv_articles": (
        "arxiv",
        {
            "jour": "DATE",
            "jour_annonce": "DATE",
            "arxiv_id": "VARCHAR",
            "titre": "VARCHAR",
            "type_annonce": "VARCHAR",
            "categories": "VARCHAR[]",
            "nb_auteurs": "INTEGER",
        },
    ),
    "github_depots": (
        "github",
        {
            "jour": "DATE",
            "depot": "VARCHAR",
            "proprietaire": "VARCHAR",
            "etoiles": "BIGINT",
            "forks": "BIGINT",
            "langage": "VARCHAR",
            "cree_le": "TIMESTAMPTZ",
            "sujets": "VARCHAR[]",
            "description": "VARCHAR",
            "requetes": "VARCHAR[]",
        },
    ),
    "openalex_articles": (
        "openalex",
        {
            "jour": "DATE",
            "arxiv_id": "VARCHAR",
            "trouve": "BOOLEAN",
            "openalex_id": "VARCHAR",
            "pays": "VARCHAR[]",
            "institutions": "STRUCT(nom VARCHAR, pays VARCHAR, type VARCHAR, ror VARCHAR)[]",
        },
    ),
    "ft_offres": (
        "francetravail",
        {
            "jour": "DATE",
            "offre_id": "VARCHAR",
            "intitule": "VARCHAR",
            "date_creation": "TIMESTAMPTZ",
            "date_actualisation": "TIMESTAMPTZ",
            "rome_code": "VARCHAR",
            "rome_libelle": "VARCHAR",
            "appellation": "VARCHAR",
            "entreprise": "VARCHAR",
            "type_contrat": "VARCHAR",
            "experience": "VARCHAR",
            "experience_libelle": "VARCHAR",
            "lieu": "VARCHAR",
            "departement": "VARCHAR",
            "secteur": "VARCHAR",
            "salaire": "VARCHAR",
            "alternance": "BOOLEAN",
            "competences": "VARCHAR[]",
            "origine": "VARCHAR",
            "description": "VARCHAR",
            "mots_cles": "VARCHAR[]",
        },
    ),
    "ft_volume": (
        "francetravail_total",
        {"jour": "DATE", "publiee_depuis_jours": "INTEGER", "total_offres": "BIGINT"},
    ),
}


def _sql_colonnes(colonnes: dict[str, str]) -> str:
    return "{" + ", ".join(f"'{nom}': '{type_}'" for nom, type_ in colonnes.items()) + "}"


def connecter(dossier_photos: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()  # en mémoire : les données restent dans les photos
    # Toujours en UTC, comme les photos : sinon un Mac à Paris et GitHub ne trouvent pas le même chiffre
    con.execute("SET TimeZone = 'UTC'")
    for table, (source, colonnes) in TABLES.items():
        fichiers = sorted((dossier_photos / source).glob("*.jsonl.gz"))
        if fichiers:
            liste = ", ".join(f"'{f.as_posix()}'" for f in fichiers)
            con.execute(
                f"CREATE VIEW {table} AS SELECT * FROM read_json([{liste}], "
                f"format = 'newline_delimited', columns = {_sql_colonnes(colonnes)})"
            )
        else:
            definition = ", ".join(f"{nom} {type_}" for nom, type_ in colonnes.items())
            con.execute(f"CREATE TABLE {table} ({definition})")
    con.execute(
        "CREATE TABLE departements_regions AS SELECT * FROM read_csv(?, header = true, "
        "columns = {'departement': 'VARCHAR', 'region': 'VARCHAR'})",
        [FICHIER_REGIONS.as_posix()],
    )
    for script in sorted(DOSSIER_SQL.glob("*.sql")):
        con.execute(script.read_text(encoding="utf-8"))
    return con
