"""OpenAlex : les labos et les pays des auteurs des articles arXiv (arXiv ne les donne pas).

API : https://developers.openalex.org
Chaque article arXiv a un DOI de la forme 10.48550/arxiv.<identifiant>. On interroge OpenAlex
par paquets de 50 DOI. Une clé (gratuite, OPENALEX_API_KEY) relève la limite quotidienne,
mais quelques dizaines d'appels par jour passent aussi sans clé.

Piège : OpenAlex met plusieurs jours à indexer un article arXiv. On interroge donc les articles
annoncés il y a 4 à 14 jours, et on réessaie chaque jour ceux qu'OpenAlex ne connaît pas encore.
"""

import time
from datetime import date

from fraser.sources.http import client, obtenir

URL = "https://api.openalex.org/works"
PAQUET = 50  # nombre de DOI par requête (filtre « OU »)
CHAMPS = "id,doi,publication_date,authorships"


def doi(arxiv_id: str) -> str:
    return f"10.48550/arxiv.{arxiv_id}"


def arxiv_id(doi_openalex: str | None) -> str | None:
    """« https://doi.org/10.48550/arxiv.2610.11111 » -> « 2610.11111 »."""
    if not doi_openalex:
        return None
    return doi_openalex.lower().rsplit("arxiv.", 1)[-1]


def recuperer(arxiv_ids: list[str], cle: str = "", pause_s: float = 0.2) -> list[dict]:
    """Les fiches OpenAlex des articles trouvés (les autres sont simplement absents)."""
    fiches: list[dict] = []
    with client() as c:
        for i in range(0, len(arxiv_ids), PAQUET):
            paquet = arxiv_ids[i : i + PAQUET]
            params = {
                "filter": "doi:" + "|".join(doi(a) for a in paquet),
                "per-page": PAQUET,
                "select": CHAMPS,
            }
            if cle:
                params["api_key"] = cle
            fiches.extend(obtenir(c, URL, params).json().get("results", []))
            time.sleep(pause_s)
    return fiches


def normaliser(fiches: list[dict], demandes: list[str], jour: date) -> list[dict]:
    """Une ligne par article demandé ; `trouve` = faux si OpenAlex ne le connaît pas encore."""
    trouves = {arxiv_id(f.get("doi")): f for f in fiches}
    lignes = []
    for ident in demandes:
        f = trouves.get(ident)
        institutions: dict[str, dict] = {}
        pays: set[str] = set()
        for auteur in (f or {}).get("authorships") or []:
            pays.update(c for c in auteur.get("countries") or [] if c)
            for inst in auteur.get("institutions") or []:
                cle = inst.get("id") or inst.get("display_name")
                if cle and cle not in institutions:
                    institutions[cle] = {
                        "nom": inst.get("display_name"),
                        "pays": inst.get("country_code"),
                        "type": inst.get("type"),
                        "ror": inst.get("ror"),
                    }
        lignes.append(
            {
                "jour": jour.isoformat(),
                "arxiv_id": ident,
                "trouve": f is not None,
                "openalex_id": (f or {}).get("id"),
                "pays": sorted(pays),
                "institutions": list(institutions.values()),
            }
        )
    return lignes
