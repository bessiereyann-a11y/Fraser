"""GitHub : les projets IA open source les plus étoilés, et les nouveaux qui montent.

API REST : https://docs.github.com/rest/search/search#search-repositories
Sans jeton : 10 recherches par minute. Avec jeton (GITHUB_TOKEN) : 30 par minute.
"""

import time
from datetime import date, timedelta

from fraser.sources.http import client

URL = "https://api.github.com/search/repositories"


def requetes(sujets: list[str], jour: date, fenetre_nouveaux_jours: int) -> dict[str, str]:
    """Deux recherches par sujet : les géants (tous temps) et les nouveaux (créés récemment)."""
    depuis = (jour - timedelta(days=fenetre_nouveaux_jours)).isoformat()
    q = {}
    for s in sujets:
        q[f"top:{s}"] = f"topic:{s}"
        q[f"nouveaux:{s}"] = f"topic:{s} created:>={depuis}"
    return q


def recuperer(requetes_: dict[str, str], jeton: str = "", pause_s: float = 2.5) -> dict[str, dict]:
    entetes = {"Accept": "application/vnd.github+json"}
    if jeton:
        entetes["Authorization"] = f"Bearer {jeton}"
    resultats = {}
    with client(entetes=entetes) as c:
        for nom, q in requetes_.items():
            r = c.get(URL, params={"q": q, "sort": "stars", "order": "desc", "per_page": 100})
            r.raise_for_status()
            resultats[nom] = r.json()
            time.sleep(pause_s)
    return resultats


def normaliser(brut: dict[str, dict], jour: date) -> list[dict]:
    """Une ligne par dépôt ; un dépôt trouvé par plusieurs recherches garde la liste de celles-ci."""
    depots: dict[str, dict] = {}
    for nom_requete, reponse in brut.items():
        for d in reponse.get("items", []):
            nom = d.get("full_name")
            if not nom:
                continue
            ligne = depots.setdefault(
                nom,
                {
                    "jour": jour.isoformat(),
                    "depot": nom,
                    "proprietaire": (d.get("owner") or {}).get("login"),
                    "etoiles": d.get("stargazers_count"),
                    "forks": d.get("forks_count"),
                    "langage": d.get("language"),
                    "cree_le": d.get("created_at"),
                    "sujets": d.get("topics") or [],
                    "description": d.get("description"),
                    "requetes": [],
                },
            )
            ligne["requetes"].append(nom_requete)
    return list(depots.values())
