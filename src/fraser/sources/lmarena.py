"""LMArena : le classement des chatbots (Claude, GPT, Gemini, Mistral...) par votes à l'aveugle.

Des internautes comparent deux réponses anonymes et votent pour la meilleure ; un score de type
Elo (comme aux échecs) en sort. LMArena publie ce classement comme jeu de données ouvert sur
Hugging Face : https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset
On télécharge le fichier Parquet (format en colonnes, comme une table BigQuery exportée) du
classement le plus récent.

Piège : le score n'a de sens que dans un même classement (même catégorie, même date de
publication). LMArena ne republie pas tous les jours : deux photos peuvent être identiques,
c'est `publie_le` qui dit quand le classement a vraiment changé.
"""

import tempfile
from datetime import date
from pathlib import Path

import duckdb
import httpx

from fraser.sources.http import client, obtenir

API = "https://huggingface.co/api/datasets"


def _fichiers_parquet(c: httpx.Client, jeu: str, config: str, partie: str) -> list[str]:
    try:
        return obtenir(c, f"{API}/{jeu}/parquet/{config}/{partie}").json()
    except httpx.HTTPStatusError as erreur:
        # Le jeu a changé d'organisation : on affiche ce qui existe pour corriger config/sources.json
        disponibles = obtenir(c, f"{API}/{jeu}/parquet").json()
        raise ValueError(
            f"{config}/{partie} introuvable ({erreur.response.status_code}) ; "
            f"disponible : {disponibles}"
        ) from erreur


def recuperer(jeu: str, config: str, partie: str) -> list[dict]:
    """Toutes les lignes du classement, telles que publiées."""
    lignes: list[dict] = []
    with client(timeout=120) as c, tempfile.TemporaryDirectory() as dossier:
        for i, url in enumerate(_fichiers_parquet(c, jeu, config, partie)):
            fichier = Path(dossier) / f"{i}.parquet"
            fichier.write_bytes(obtenir(c, url).content)
            resultat = duckdb.sql(f"SELECT * FROM read_parquet('{fichier.as_posix()}')")
            colonnes = resultat.columns
            lignes.extend(dict(zip(colonnes, ligne, strict=True)) for ligne in resultat.fetchall())
    return lignes


# Nos colonnes -> noms possibles dans le jeu de LMArena (le premier présent gagne)
COLONNES = {
    "modele": ("model_name", "model", "name"),
    "organisation": ("organization", "org"),
    "licence": ("license",),
    "categorie": ("category",),
    "rang": ("rank",),
    "score": ("rating", "score", "elo"),
    "score_bas": ("rating_lower",),
    "score_haut": ("rating_upper",),
    "nb_votes": ("vote_count", "votes", "num_battles"),
    "publie_le": ("leaderboard_publish_date", "publish_date", "date"),
}


def _texte(valeur):
    """Les dates et les nombres spéciaux deviennent du texte ou des nombres simples (JSON)."""
    if valeur is None or isinstance(valeur, (str, int, float, bool)):
        return valeur
    if hasattr(valeur, "isoformat"):
        return valeur.isoformat()
    return str(valeur)


def normaliser(brut: list[dict], jour: date) -> list[dict]:
    if brut and not any(n in brut[0] for n in COLONNES["score"]):
        raise ValueError(f"colonnes inattendues dans le jeu LMArena : {sorted(brut[0])}")
    lignes = []
    for b in brut:
        ligne = {"jour": jour.isoformat()}
        for notre_nom, possibles in COLONNES.items():
            ligne[notre_nom] = _texte(next((b[n] for n in possibles if n in b), None))
        if ligne["modele"]:
            lignes.append(ligne)
    return lignes
