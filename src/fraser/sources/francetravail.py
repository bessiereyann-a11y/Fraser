"""France Travail : les offres d'emploi IA et data publiées en France.

API « Offres d'emploi v2 » : https://francetravail.io/data/api/offres-emploi
Accès gratuit avec un identifiant et une clé secrète (FRANCE_TRAVAIL_ID, FRANCE_TRAVAIL_SECRET),
échangés contre un jeton valable quelques minutes.

Limites de l'API : 150 offres par page, 3 150 offres au plus par recherche.
On fait donc une recherche par mot-clé, puis on retire les doublons (une offre trouvée par
« IA » et par « machine learning » ne compte qu'une fois).

Accord de France Travail (ticket INC2761243, 06/11/2026) : les offres ne sont ni publiées ni
diffusées. Le dépôt étant public, sa photo ne garde que des totaux (`compter`). Les offres
complètes (`brut`) vont seulement dans le dépôt privé de Yann, 12 mois au plus. Tout changement
d'usage (publication, conservation, IA...) doit être signalé à France Travail AVANT.
"""

import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date

import httpx

from fraser.sources.http import client, obtenir

URL_JETON = "https://entreprise.francetravail.fr/connexion/oauth2/access_token"
URL_RECHERCHE = "https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search"
SCOPE = "api_offresdemploiv2 o2dsoffre"
TAILLE_PAGE = 150
MAX_PAR_RECHERCHE = 3150  # l'API refuse d'aller au-delà de la position 3 149
# Limite de l'API : 10 appels par seconde. Une pause entre deux appels nous garde à 5 au plus.
PAUSE_S = 0.2


class IdentifiantsManquants(RuntimeError):
    pass


def jeton(c: httpx.Client, identifiant: str, secret: str) -> str:
    if not (identifiant and secret):
        raise IdentifiantsManquants(
            "identifiants France Travail absents (FRANCE_TRAVAIL_ID et FRANCE_TRAVAIL_SECRET)"
        )
    formulaire = {"grant_type": "client_credentials", "scope": SCOPE}
    # Méthode de la documentation : identifiant et clé dans le formulaire
    r = c.post(
        URL_JETON,
        params={"realm": "/partenaire"},
        data={**formulaire, "client_id": identifiant, "client_secret": secret},
    )
    if r.status_code in (400, 401) and "invalid_client" in r.text:
        # Autre méthode standard OAuth : identifiant et clé dans l'en-tête (« Basic »)
        r = c.post(
            URL_JETON,
            params={"realm": "/partenaire"},
            data=formulaire,
            auth=(identifiant, secret),
        )
    r.raise_for_status()
    return r.json()["access_token"]


def total_annonce(r: httpx.Response) -> int | None:
    """Le nombre total d'offres trouvées, lu dans l'en-tête « Content-Range: offres 0-149/1234 »."""
    m = re.search(r"/(\d+)\s*$", r.headers.get("Content-Range", ""))
    return int(m.group(1)) if m else None


def _page(c: httpx.Client, params: dict, debut: int, fin: int) -> httpx.Response:
    return obtenir(c, URL_RECHERCHE, {**params, "range": f"{debut}-{fin}"}, pause_s=2.0)


def rechercher(c: httpx.Client, params: dict, pause_s: float = PAUSE_S) -> list[dict]:
    """Toutes les offres d'une recherche, page par page."""
    offres: list[dict] = []
    debut = 0
    while debut < MAX_PAR_RECHERCHE:
        r = _page(c, params, debut, debut + TAILLE_PAGE - 1)
        if r.status_code == 204:  # aucune offre
            break
        page = r.json().get("resultats", [])
        offres.extend(page)
        total = total_annonce(r)
        debut += TAILLE_PAGE
        if len(page) < TAILLE_PAGE or (total is not None and debut >= total):
            break
        time.sleep(pause_s)
    return offres


@contextmanager
def _client_connecte(identifiant: str, secret: str) -> Iterator[httpx.Client]:
    # Le jeton se demande une fois le client ouvert : httpx refuse d'ouvrir (« with ») un client
    # qui a déjà servi
    with client(entetes={"Accept": "application/json"}) as c:
        c.headers["Authorization"] = f"Bearer {jeton(c, identifiant, secret)}"
        yield c


def recuperer(
    identifiant: str, secret: str, mots_cles: list[str], publiee_depuis_jours: int
) -> dict[str, list[dict]]:
    """Une recherche par mot-clé : {mot-clé: [offres brutes]}."""
    resultats = {}
    with _client_connecte(identifiant, secret) as c:
        for mot in mots_cles:
            if resultats:
                time.sleep(PAUSE_S)
            resultats[mot] = rechercher(c, {"motsCles": mot, "publieeDepuis": publiee_depuis_jours})
    return resultats


def recuperer_total(identifiant: str, secret: str, publiee_depuis_jours: int) -> int:
    """Le nombre de toutes les offres publiées sur la même période, IA ou pas (le dénominateur)."""
    with _client_connecte(identifiant, secret) as c:
        r = _page(c, {"publieeDepuis": publiee_depuis_jours}, 0, 0)
        if r.status_code == 204:
            return 0
        total = total_annonce(r)
        if total is None:
            raise ValueError("en-tête Content-Range absent : total des offres inconnu")
        return total


def departement(lieu: dict) -> str | None:
    """« 75 - Paris 15e » -> « 75 » ; sinon les premiers chiffres du code postal."""
    m = re.match(r"\s*(\d{2,3}|2A|2B)\s*-", lieu.get("libelle") or "")
    if m:
        return m.group(1)
    cp = lieu.get("codePostal") or ""
    if len(cp) == 5 and cp.isdigit() and not cp.startswith("20"):  # Corse : 2A ou 2B, ambigu
        return cp[:3] if cp.startswith("97") else cp[:2]
    return None


def normaliser(brut: dict[str, list[dict]], jour: date) -> list[dict]:
    """Une ligne par offre ; une offre trouvée par plusieurs mots-clés garde la liste de ceux-ci.

    Seulement les champs déclarés à France Travail : pas d'entreprise, de salaire, de lieu
    exact ni de texte de l'offre. Ces lignes restent en mémoire : voir `compter`.
    """
    offres: dict[str, dict] = {}
    for mot, resultats in brut.items():
        for o in resultats:
            identifiant = o.get("id")
            if not identifiant:
                continue
            if identifiant in offres:
                offres[identifiant]["mots_cles"].append(mot)
                continue
            lieu = o.get("lieuTravail") or {}
            offres[identifiant] = {
                "jour": jour.isoformat(),
                "offre_id": identifiant,
                "intitule": o.get("intitule"),
                "date_creation": o.get("dateCreation"),
                "rome_code": o.get("romeCode"),
                "rome_libelle": o.get("romeLibelle"),
                "appellation": o.get("appellationlibelle"),
                "type_contrat": o.get("typeContrat"),
                "experience": o.get("experienceExige"),
                "experience_libelle": o.get("experienceLibelle"),
                "departement": departement(lieu),
                "secteur": o.get("secteurActiviteLibelle"),
                "alternance": o.get("alternance"),
                "competences": [
                    c["libelle"] for c in o.get("competences") or [] if c.get("libelle")
                ],
                "mots_cles": [mot],
            }
    return list(offres.values())


def brut(reponses: dict[str, list[dict]], jour: date) -> list[dict]:
    """Les offres telles que l'API les donne, une fois chacune, avec les mots-clés qui l'ont
    trouvée. Pour le dépôt privé seulement : elles contiennent entreprise, salaire, texte..."""
    offres: dict[str, dict] = {}
    for mot, resultats in reponses.items():
        for o in resultats:
            identifiant = o.get("id")
            if not identifiant:
                continue
            ligne = offres.setdefault(
                identifiant, {"jour": jour.isoformat(), "mots_cles": [], "offre": o}
            )
            ligne["mots_cles"].append(mot)
    return list(offres.values())


# Dimension -> champ de `normaliser` (une liste : une offre compte pour chacune de ses valeurs)
DIMENSIONS = {
    "metier": "rome_libelle",
    "appellation": "appellation",
    "departement": "departement",
    "contrat": "type_contrat",
    "experience": "experience_libelle",
    "secteur": "secteur",
    "alternance": "alternance",
    "competence": "competences",
    "mot_cle": "mots_cles",
}


def compter(offres: list[dict], jour: date) -> list[dict]:
    """La photo publiée : le nombre d'offres par dimension et par valeur, jamais les offres.

    Une ligne `dimension = "tout"` donne le nombre d'offres IA et data du jour.
    """
    comptes: dict[tuple[str, str | None], int] = {("tout", None): len(offres)}
    for o in offres:
        for dimension, champ in DIMENSIONS.items():
            valeurs = o.get(champ)
            for v in valeurs if isinstance(valeurs, list) else [valeurs]:
                if v is None or v == "":
                    continue
                cle = (dimension, str(v).lower() if isinstance(v, bool) else str(v))
                comptes[cle] = comptes.get(cle, 0) + 1
    return [
        {"jour": jour.isoformat(), "dimension": d, "valeur": v, "nb_offres": nb}
        for (d, v), nb in sorted(comptes.items(), key=lambda x: (x[0][0], x[0][1] or ""))
    ]
