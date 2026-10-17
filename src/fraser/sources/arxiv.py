"""arXiv : les articles IA annoncés chaque jour, via le flux RSS officiel.

Flux public, sans clé : https://info.arxiv.org/help/rss.html
Pourquoi pas l'API de recherche (export.arxiv.org) ? Elle refuse les requêtes venant de
GitHub Actions (HTTP 406, testé le 16/10/2026), alors que le flux RSS répond en 0,3 s.

arXiv annonce les nouveautés du dimanche au jeudi soir (heure de New York) :
le flux est vide le samedi et le dimanche, c'est normal.
"""

import xml.etree.ElementTree as ET
from datetime import date
from email.utils import parsedate_to_datetime

from fraser.sources.http import client, obtenir

URL = "https://rss.arxiv.org/rss/"
NS = {"arxiv": "http://arxiv.org/schemas/atom", "dc": "http://purl.org/dc/elements/1.1/"}


def url(categories: list[str]) -> str:
    return URL + "+".join(categories)  # un seul flux pour toutes les catégories


def recuperer(categories: list[str]) -> str:
    with client(timeout=120) as c:
        return obtenir(c, url(categories)).text


def normaliser(xml: str, jour: date) -> list[dict]:
    articles: dict[str, dict] = {}
    for item in ET.fromstring(xml).iter("item"):
        # « oai:arXiv.org:2610.12345v1 » -> « 2610.12345 »
        ident = item.findtext("guid", "").rsplit(":", 1)[-1].split("v")[0]
        if not ident:
            continue
        auteurs = item.findtext("dc:creator", "", NS)
        date_rss = item.findtext("pubDate")
        categories = [c.text for c in item.findall("category") if c.text]
        articles[ident] = {
            "jour": jour.isoformat(),
            "jour_annonce": parsedate_to_datetime(date_rss).date().isoformat()
            if date_rss
            else None,
            "arxiv_id": ident,
            "titre": " ".join(item.findtext("title", "").split()),
            "type_annonce": item.findtext("arxiv:announce_type", None, NS),
            "categories": categories,
            "nb_auteurs": len([a for a in auteurs.split(",") if a.strip()]),
        }
    return list(articles.values())
