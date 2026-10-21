"""Hugging Face Daily Papers : les articles IA mis en avant chaque jour par la communauté.

API publique, sans clé : https://huggingface.co/api/daily_papers?date=AAAA-MM-JJ
Chaque article est un article arXiv (même identifiant) : on peut donc le relier à
`arxiv_articles` et à `openalex_articles`.

Piège : les votes (`upvotes`) continuent de monter pendant plusieurs jours. On photographie
la liste de la veille, presque complète, et chaque photo garde les votes de ce jour-là.
"""

from datetime import date, timedelta

from fraser.sources.http import client, obtenir

URL = "https://huggingface.co/api/daily_papers"


def recuperer(jour_papiers: date, limite: int = 100) -> list[dict]:
    with client() as c:
        return obtenir(c, URL, {"date": jour_papiers.isoformat(), "limit": limite}).json()


def jour_a_photographier(jour: date) -> date:
    """La liste de la veille : celle du jour même se remplit encore."""
    return jour - timedelta(days=1)


def normaliser(brut: list[dict], jour: date, jour_papiers: date) -> list[dict]:
    lignes = []
    for rang, item in enumerate(brut, start=1):
        papier = item.get("paper") or {}
        ident = papier.get("id")
        if not ident:
            continue
        organisation = papier.get("organization") or item.get("organization") or {}
        lignes.append(
            {
                "jour": jour.isoformat(),
                "jour_papiers": jour_papiers.isoformat(),
                "rang": rang,
                "arxiv_id": ident,
                "titre": papier.get("title") or item.get("title"),
                "votes": papier.get("upvotes"),
                "nb_commentaires": item.get("numComments"),
                "nb_auteurs": len(papier.get("authors") or []),
                "publie_le": papier.get("publishedAt"),
                "organisation": organisation.get("fullname") or organisation.get("name"),
                "depot_github": papier.get("githubRepo"),
                "etoiles_github": papier.get("githubStars"),
                "mots_cles_ia": papier.get("ai_keywords") or [],
            }
        )
    return lignes
