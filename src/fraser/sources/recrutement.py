"""Les offres d'emploi publiées par les labos et start-up IA eux-mêmes.

Les entreprises publient leurs offres via un outil de recrutement (un « ATS »). Quatre d'entre eux
ont une API publique, gratuite et sans clé, faite pour afficher les offres sur n'importe quel site :
  - Greenhouse : https://boards-api.greenhouse.io/v1/boards/<identifiant>/jobs
  - Lever      : https://api.lever.co/v0/postings/<identifiant> (api.eu.lever.co pour l'Europe)
  - Ashby      : https://api.ashbyhq.com/posting-api/job-board/<identifiant>
  - Workable   : https://apply.workable.com/api/v1/widget/accounts/<identifiant>
Et un cinquième, Teamtailor, publie un flux RSS (du XML) sur le site carrières lui-même :
  - Teamtailor : https://<site carrières>/jobs.rss (l'identifiant est l'adresse du site)
La liste des entreprises suivies est dans config/recruteurs.csv (à compléter à la main).

On ne garde pas le texte des offres (trop lourd dans git) : seulement les compétences de
config/competences.json qu'il mentionne. Piège : une compétence citée « en bonus » compte autant
qu'une compétence exigée.
"""

import csv
import html
import re
import time
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx

from fraser.sources.http import client, obtenir

URLS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{id}/jobs?content=true",
    "greenhouse_eu": "https://boards-api.eu.greenhouse.io/v1/boards/{id}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{id}?mode=json",
    "lever_eu": "https://api.eu.lever.co/v0/postings/{id}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{id}",
    "workable": "https://apply.workable.com/api/v1/widget/accounts/{id}?details=true",
    "teamtailor": "https://{id}/jobs.rss",
}

# Mots qui signalent un poste en France dans le lieu indiqué par l'entreprise
FRANCE = re.compile(
    r"\b(france|paris|lyon|marseille|toulouse|bordeaux|lille|nantes|grenoble|nice|"
    r"montpellier|rennes|strasbourg|sophia|île-de-france|ile-de-france)\b",
    re.IGNORECASE,
)


def lire_recruteurs(fichier: Path) -> list[dict]:
    with open(fichier, encoding="utf-8", newline="") as f:
        return [ligne for ligne in csv.DictReader(f) if ligne.get("ats") in URLS]


def texte_brut(contenu: str | None) -> str:
    """HTML (parfois échappé, comme chez Greenhouse) -> texte simple."""
    texte = html.unescape(contenu or "")
    texte = re.sub(r"<[^>]+>", " ", texte)
    return re.sub(r"\s+", " ", html.unescape(texte)).strip()


def motifs_competences(competences: dict[str, list[str]]) -> dict[str, re.Pattern]:
    """{"SQL": ["sql"], "LLM": ["llm", "large language model"]} -> une expression par compétence.

    Les mots sont cherchés entiers (un « s » de pluriel est permis) : « sql » ne trouve pas
    « nosql », et « llm » trouve « LLMs ».
    """
    return {
        nom: re.compile(
            r"(?<![\w+#.])(" + "|".join(re.escape(m) for m in mots) + r")s?(?![\w+#])",
            re.IGNORECASE,
        )
        for nom, mots in competences.items()
    }


def trouver_competences(texte: str, motifs: dict[str, re.Pattern]) -> list[str]:
    return sorted(nom for nom, motif in motifs.items() if motif.search(texte))


def _date(valeur) -> str | None:
    """Les ATS donnent la date en texte ISO, ou en millisecondes depuis 1970 (Lever)."""
    if valeur is None or valeur == "":
        return None
    if isinstance(valeur, (int, float)):
        return datetime.fromtimestamp(valeur / 1000, UTC).isoformat()
    return str(valeur)


def _greenhouse(brut: dict) -> list[dict]:
    return [
        {
            "offre_id": str(o.get("id")),
            "intitule": o.get("title"),
            "equipe": ", ".join(d.get("name", "") for d in o.get("departments") or []) or None,
            "lieu": (o.get("location") or {}).get("name"),
            "contrat": None,
            "teletravail": None,
            "publie_le": _date(o.get("first_published") or o.get("updated_at")),
            "url": o.get("absolute_url"),
            "texte": texte_brut(o.get("content")),
        }
        for o in brut.get("jobs", [])
    ]


def _lever(brut: list) -> list[dict]:
    offres = []
    for o in brut:
        cat = o.get("categories") or {}
        listes = " ".join(
            f"{l.get('text', '')} {texte_brut(l.get('content'))}" for l in o.get("lists") or []
        )
        offres.append(
            {
                "offre_id": str(o.get("id")),
                "intitule": o.get("text"),
                "equipe": cat.get("team") or cat.get("department"),
                "lieu": " / ".join(cat.get("allLocations") or []) or cat.get("location"),
                "contrat": cat.get("commitment"),
                "teletravail": o.get("workplaceType"),
                "publie_le": _date(o.get("createdAt")),
                "url": o.get("hostedUrl"),
                "texte": f"{o.get('descriptionPlain') or ''} {listes} {o.get('additionalPlain') or ''}",
            }
        )
    return offres


def _ashby(brut: dict) -> list[dict]:
    offres = []
    for o in brut.get("jobs", []):
        lieux = [o.get("location")] + [s.get("location") for s in o.get("secondaryLocations") or []]
        offres.append(
            {
                "offre_id": str(o.get("id")),
                "intitule": o.get("title"),
                "equipe": o.get("team") or o.get("department"),
                "lieu": " / ".join(l for l in lieux if l) or None,
                "contrat": o.get("employmentType"),
                "teletravail": "remote" if o.get("isRemote") else o.get("workplaceType"),
                "publie_le": _date(o.get("publishedAt")),
                "url": o.get("jobUrl"),
                "texte": o.get("descriptionPlain") or texte_brut(o.get("descriptionHtml")),
            }
        )
    return offres


def _workable(brut: dict) -> list[dict]:
    offres = []
    for o in brut.get("jobs", []):
        lieux = [
            ", ".join(x for x in (l.get("city"), l.get("country")) if x)
            for l in o.get("locations") or []
        ] or [", ".join(x for x in (o.get("city"), o.get("country")) if x)]
        offres.append(
            {
                "offre_id": str(o.get("shortcode") or o.get("code") or o.get("url")),
                "intitule": o.get("title"),
                "equipe": o.get("department") or o.get("function"),
                "lieu": " / ".join(l for l in lieux if l) or None,
                "contrat": o.get("employment_type"),
                "teletravail": "remote" if o.get("telecommuting") else None,
                "publie_le": _date(o.get("published_on") or o.get("created_at")),
                "url": o.get("url") or o.get("shortlink"),
                "texte": texte_brut(o.get("description")),
            }
        )
    return offres


def _date_rss(valeur: str | None) -> str | None:
    """Les flux RSS écrivent la date à l'anglaise (« Tue, 28 Oct 2026 10:00:00 +0100 »)."""
    return parsedate_to_datetime(valeur).isoformat() if valeur else None


def _teamtailor(brut: str) -> list[dict]:
    """Flux RSS : les balises propres à Teamtailor (tt:city…) sont lues sans leur préfixe."""

    def enfants(noeud: ET.Element, nom: str) -> list[ET.Element]:
        return [e for e in noeud.iter() if e.tag.rsplit("}", 1)[-1] == nom]

    def valeur(noeud: ET.Element, nom: str) -> str | None:
        trouves = enfants(noeud, nom)
        return (trouves[0].text or "").strip() or None if trouves else None

    offres = []
    for o in ET.fromstring(brut).iter("item"):
        lieux = [
            ", ".join(x for x in (valeur(l, "city"), valeur(l, "country")) if x)
            for l in enfants(o, "location")
        ]
        offres.append(
            {
                "offre_id": valeur(o, "guid") or valeur(o, "link"),
                "intitule": valeur(o, "title"),
                "equipe": valeur(o, "department"),
                "lieu": " / ".join(l for l in lieux if l) or None,
                "contrat": None,
                "teletravail": valeur(o, "remoteStatus"),
                "publie_le": _date_rss(valeur(o, "pubDate")),
                "url": valeur(o, "link"),
                "texte": texte_brut(valeur(o, "description")),
            }
        )
    return offres


LECTEURS = {
    "greenhouse": _greenhouse,
    "greenhouse_eu": _greenhouse,
    "lever": _lever,
    "lever_eu": _lever,
    "ashby": _ashby,
    "workable": _workable,
    "teamtailor": _teamtailor,
}


def recuperer(recruteurs: list[dict], pause_s: float = 0.5) -> tuple[dict[str, tuple], dict]:
    """({entreprise: (recruteur, réponse brute)}, {entreprise: erreur}).

    Une entreprise qui a changé d'outil de recrutement ne bloque pas les autres.
    """
    reponses, erreurs = {}, {}
    with client() as c:
        for r in recruteurs:
            url = URLS[r["ats"]].format(id=r["identifiant"])
            try:
                reponse = obtenir(c, url, essais=2, pause_s=2.0)
                brut = reponse.text if r["ats"] == "teamtailor" else reponse.json()
                reponses[r["entreprise"]] = (r, brut)
            except httpx.HTTPStatusError as erreur:
                erreurs[r["entreprise"]] = f"HTTP {erreur.response.status_code}"
            except Exception as erreur:  # noqa: BLE001
                erreurs[r["entreprise"]] = type(erreur).__name__
            time.sleep(pause_s)
    return reponses, erreurs


def normaliser(
    reponses: dict[str, tuple], competences: dict[str, list[str]], jour: date
) -> list[dict]:
    """Une ligne par offre et par entreprise, avec les compétences citées (sans le texte)."""
    motifs = motifs_competences(competences)
    lignes = []
    for entreprise, (recruteur, brut) in reponses.items():
        for o in LECTEURS[recruteur["ats"]](brut):
            texte = o.pop("texte") or ""
            lieu = o.get("lieu") or ""
            lignes.append(
                {
                    "jour": jour.isoformat(),
                    "entreprise": entreprise,
                    "pays_siege": recruteur.get("pays") or None,
                    "ats": recruteur["ats"],
                    **o,
                    "en_france": bool(FRANCE.search(lieu)),
                    "competences": trouver_competences(f"{o['intitule'] or ''} {texte}", motifs),
                }
            )
    return lignes
