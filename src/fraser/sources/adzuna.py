"""Adzuna : des offres d'emploi IA et data en France, en attendant l'accès France Travail.

Adzuna est un moteur de recherche d'emploi qui rassemble les offres de nombreux sites.
API : https://developer.adzuna.com (gratuite, identifiants ADZUNA_APP_ID et ADZUNA_APP_KEY).
Limites du compte gratuit : environ 25 appels par minute et 250 par jour. On fait donc une
seule recherche par mot-clé, sur 1 ou 2 pages de 50 offres : une vingtaine d'appels par jour.

Pièges : la description n'est qu'un extrait (environ 500 caractères) ; une même offre peut
venir de plusieurs sites (Adzuna retire une partie des doublons, pas tous) ; le salaire est
parfois estimé par Adzuna (`salaire_estime`), pas écrit dans l'offre.
"""

import time
from datetime import date

import httpx

from fraser.sources.http import client, obtenir

URL = "https://api.adzuna.com/v1/api/jobs/fr/search/{page}"
TAILLE_PAGE = 50


class IdentifiantsManquants(RuntimeError):
    pass


def _parametres(app_id: str, app_key: str, **autres) -> dict:
    if not (app_id and app_key):
        raise IdentifiantsManquants("identifiants Adzuna absents (ADZUNA_APP_ID et ADZUNA_APP_KEY)")
    return {"app_id": app_id, "app_key": app_key, "content-type": "application/json", **autres}


def _page(c: httpx.Client, page: int, params: dict) -> dict:
    return obtenir(c, URL.format(page=page), params, pause_s=3.0).json()


def recuperer(
    app_id: str,
    app_key: str,
    mots_cles: list[str],
    publiee_depuis_jours: int,
    pages_max: int,
    pause_s: float = 2.5,
) -> dict[str, list[dict]]:
    """Une recherche par mot-clé (expression exacte) : {mot-clé: [offres brutes]}."""
    brut: dict[str, list[dict]] = {}
    with client() as c:
        for mot in mots_cles:
            params = _parametres(
                app_id,
                app_key,
                what_phrase=mot,
                max_days_old=publiee_depuis_jours,
                results_per_page=TAILLE_PAGE,
                sort_by="date",
            )
            offres: list[dict] = []
            for page in range(1, pages_max + 1):
                resultats = _page(c, page, params).get("results", [])
                offres.extend(resultats)
                time.sleep(pause_s)  # reste sous la limite d'appels par minute
                if len(resultats) < TAILLE_PAGE:
                    break
            brut[mot] = offres
    return brut


def recuperer_total(app_id: str, app_key: str, publiee_depuis_jours: int) -> int:
    """Le nombre de toutes les offres publiées sur la même période, IA ou pas (le dénominateur)."""
    with client() as c:
        params = _parametres(app_id, app_key, max_days_old=publiee_depuis_jours, results_per_page=1)
        return int(_page(c, 1, params)["count"])


def normaliser(brut: dict[str, list[dict]], jour: date) -> list[dict]:
    """Une ligne par offre ; une offre trouvée par plusieurs mots-clés garde la liste de ceux-ci."""
    offres: dict[str, dict] = {}
    for mot, resultats in brut.items():
        for o in resultats:
            identifiant = str(o.get("id") or "")
            if not identifiant:
                continue
            if identifiant in offres:
                offres[identifiant]["mots_cles"].append(mot)
                continue
            lieu = o.get("location") or {}
            # area : ["France", "Ile-de-France", "Paris", ...] du plus large au plus précis
            zones = lieu.get("area") or []
            offres[identifiant] = {
                "jour": jour.isoformat(),
                "offre_id": identifiant,
                "intitule": o.get("title"),
                "date_creation": o.get("created"),
                "entreprise": (o.get("company") or {}).get("display_name"),
                "lieu": lieu.get("display_name"),
                "region": zones[1] if len(zones) > 1 else None,
                "departement": zones[2] if len(zones) > 2 else None,
                "categorie": (o.get("category") or {}).get("label"),
                "type_contrat": o.get("contract_type"),
                "temps": o.get("contract_time"),
                "salaire_min": o.get("salary_min"),
                "salaire_max": o.get("salary_max"),
                "salaire_estime": str(o.get("salary_is_predicted")) == "1",
                "description": o.get("description"),
                "url": o.get("redirect_url"),
                "mots_cles": [mot],
            }
    return list(offres.values())
