"""arXiv : toutes les prépublications IA soumises un jour donné.

API publique, sans clé : https://info.arxiv.org/help/api/
Règle d'arXiv : une requête toutes les 3 secondes au maximum.
On collecte le jour J-2, le temps que les soumissions soient indexées.
"""

import time
import xml.etree.ElementTree as ET
from datetime import date

from fraser.sources.http import client

URL = "https://export.arxiv.org/api/query"
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
    "opensearch": "http://a9.com/-/spec/opensearch/1.1/",
}
PAR_PAGE = 500


def requete(categories: list[str], jour_soumission: date) -> str:
    cats = " OR ".join(f"cat:{c}" for c in categories)
    j = jour_soumission.strftime("%Y%m%d")
    return f"({cats}) AND submittedDate:[{j}0000 TO {j}2359]"


def recuperer(categories: list[str], jour_soumission: date, pause_s: float = 3.0) -> list[str]:
    """Renvoie les pages Atom (XML brut), autant que nécessaire pour tout récupérer."""
    pages: list[str] = []
    debut, total = 0, None
    with client(timeout=120) as c:
        while total is None or debut < total:
            r = c.get(
                URL,
                params={
                    "search_query": requete(categories, jour_soumission),
                    "start": debut,
                    "max_results": PAR_PAGE,
                    "sortBy": "submittedDate",
                    "sortOrder": "ascending",
                },
            )
            r.raise_for_status()
            pages.append(r.text)
            total = nombre_total(r.text)
            debut += PAR_PAGE
            if debut < total:
                time.sleep(pause_s)
    return pages


def nombre_total(xml: str) -> int:
    noeud = ET.fromstring(xml).find("opensearch:totalResults", NS)
    return int(noeud.text) if noeud is not None and noeud.text else 0


def normaliser(pages: list[str], jour: date, jour_soumission: date) -> list[dict]:
    articles: dict[str, dict] = {}
    for xml in pages:
        for e in ET.fromstring(xml).findall("atom:entry", NS):
            url = e.findtext("atom:id", "", NS)
            # « http://arxiv.org/abs/2610.12345v2 » -> « 2610.12345 »
            ident = url.rsplit("/abs/", 1)[-1].split("v")[0]
            if not ident:
                continue
            principale = e.find("arxiv:primary_category", NS)
            articles[ident] = {
                "jour": jour.isoformat(),
                "jour_soumission": jour_soumission.isoformat(),
                "arxiv_id": ident,
                "titre": " ".join(e.findtext("atom:title", "", NS).split()),
                "publie_le": e.findtext("atom:published", None, NS),
                "categorie_principale": principale.get("term") if principale is not None else None,
                "categories": [c.get("term") for c in e.findall("atom:category", NS)],
                "nb_auteurs": len(e.findall("atom:author", NS)),
            }
    return list(articles.values())
