"""Collecte : prend la photo du jour de chaque source et l'écrit sur disque.

Chaque source est isolée : si l'une tombe en panne, les autres sont quand même photographiées.
"""

from collections.abc import Callable
from datetime import UTC, date, datetime

from fraser import photos
from fraser.config import Config
from fraser.sources import (
    adzuna,
    arxiv,
    francetravail,
    github,
    hf_papiers,
    huggingface,
    lmarena,
    openalex,
)

SOURCES = (
    "huggingface",
    "hf_papiers",
    "arxiv",
    "github",
    "lmarena",
    "openalex",
    "francetravail",
    "francetravail_total",
    "adzuna",
    "adzuna_total",
)
# Sources qui peuvent légitimement ne rien renvoyer (arXiv n'annonce rien le week-end)
# (OpenAlex aussi : rien à demander tant que les photos arXiv sont trop récentes ;
# Daily Papers : peu ou pas d'articles mis en avant certains week-ends)
VIDE_POSSIBLE = {"arxiv", "openalex", "hf_papiers"}
# Une source dont la section de config/sources.json porte "actif": false n'est pas photographiée
EN_VEILLE = "en veille"
# Passage de rattrapage (--manquantes) : une source déjà photographiée aujourd'hui n'est pas refaite
DEJA_FAITE = "déjà faite"


def aujourd_hui() -> date:
    return datetime.now(UTC).date()


def _photo_huggingface(cfg: Config, jour: date) -> list[dict]:
    r = cfg.sources()["huggingface"]
    return huggingface.normaliser(
        huggingface.recuperer(r["nb_tendance"], r["nb_telechargements"]), jour
    )


def _photo_hf_papiers(cfg: Config, jour: date) -> list[dict]:
    veille = hf_papiers.jour_a_photographier(jour)
    brut = hf_papiers.recuperer(veille, cfg.sources()["hf_papiers"]["limite"])
    return hf_papiers.normaliser(brut, jour, veille)


def _photo_lmarena(cfg: Config, jour: date) -> list[dict]:
    r = cfg.sources()["lmarena"]
    return lmarena.normaliser(lmarena.recuperer(r["jeu"], r["config"], r["partie"]), jour)


def _photo_adzuna(cfg: Config, jour: date) -> list[dict]:
    r = cfg.sources()["adzuna"]
    brut = adzuna.recuperer(
        cfg.adzuna_id, cfg.adzuna_cle, r["mots_cles"], r["publiee_depuis_jours"], r["pages_max"]
    )
    return adzuna.normaliser(brut, jour)


def _photo_adzuna_total(cfg: Config, jour: date) -> list[dict]:
    depuis = cfg.sources()["adzuna"]["publiee_depuis_jours"]
    total = adzuna.recuperer_total(cfg.adzuna_id, cfg.adzuna_cle, depuis)
    return [{"jour": jour.isoformat(), "publiee_depuis_jours": depuis, "total_offres": total}]


def _photo_arxiv(cfg: Config, jour: date) -> list[dict]:
    return arxiv.normaliser(arxiv.recuperer(cfg.sources()["arxiv"]["categories"]), jour)


def _photo_github(cfg: Config, jour: date) -> list[dict]:
    r = cfg.sources()["github"]
    q = github.requetes(r["sujets"], jour, r["fenetre_nouveaux_jours"])
    return github.normaliser(github.recuperer(q, cfg.jeton_github), jour)


def _photo_francetravail(cfg: Config, jour: date) -> list[dict]:
    r = cfg.sources()["francetravail"]
    brut = francetravail.recuperer(
        cfg.france_travail_id, cfg.france_travail_secret, r["mots_cles"], r["publiee_depuis_jours"]
    )
    return francetravail.normaliser(brut, jour)


def _photo_francetravail_total(cfg: Config, jour: date) -> list[dict]:
    """Une seule ligne : combien d'offres, toutes confondues, sur la même période."""
    depuis = cfg.sources()["francetravail"]["publiee_depuis_jours"]
    total = francetravail.recuperer_total(cfg.france_travail_id, cfg.france_travail_secret, depuis)
    return [{"jour": jour.isoformat(), "publiee_depuis_jours": depuis, "total_offres": total}]


def a_demander_a_openalex(cfg: Config, jour: date) -> list[str]:
    """Les articles arXiv annoncés il y a 4 à 14 jours qu'OpenAlex n'a pas encore renseignés."""
    from fraser.storage.db import connecter

    r = cfg.sources()["openalex"]
    with connecter(cfg.dossier_photos) as con:
        lignes = con.execute(
            """
            SELECT DISTINCT arxiv_id FROM arxiv_articles
            WHERE type_annonce IN ('new', 'cross')
              AND jour_annonce BETWEEN ?::DATE - ?::INTEGER AND ?::DATE - ?::INTEGER
              AND arxiv_id NOT IN (SELECT arxiv_id FROM openalex_articles WHERE trouve)
            ORDER BY arxiv_id
            """,
            [jour, r["fenetre_max_jours"], jour, r["delai_min_jours"]],
        ).fetchall()
    return [ligne[0] for ligne in lignes]


def _photo_openalex(cfg: Config, jour: date) -> list[dict]:
    demandes = a_demander_a_openalex(cfg, jour)
    if not demandes:
        return []
    return openalex.normaliser(openalex.recuperer(demandes, cfg.cle_openalex), demandes, jour)


PHOTOGRAPHES: dict[str, Callable[[Config, date], list[dict]]] = {
    "huggingface": _photo_huggingface,
    "hf_papiers": _photo_hf_papiers,
    "arxiv": _photo_arxiv,
    "github": _photo_github,
    "lmarena": _photo_lmarena,
    "openalex": _photo_openalex,
    "francetravail": _photo_francetravail,
    "francetravail_total": _photo_francetravail_total,
    "adzuna": _photo_adzuna,
    "adzuna_total": _photo_adzuna_total,
}


def collecter(
    cfg: Config,
    sources: list[str] | None = None,
    jour: date | None = None,
    manquantes: bool = False,
) -> dict:
    """Renvoie, pour chaque source, le nombre de lignes photographiées, EN_VEILLE, DEJA_FAITE
    ou l'erreur.

    `manquantes` : le filet de sécurité de l'après-midi. Il ne refait que les photos absentes,
    pour qu'un passage de nuit raté (ou une source en panne la nuit) ne laisse pas de trou.
    """
    jour = jour or aujourd_hui()
    bilan: dict[str, int | str] = {}
    for nom in sources or SOURCES:
        if not cfg.sources().get(nom.removesuffix("_total"), {}).get("actif", True):
            bilan[nom] = EN_VEILLE
            continue
        if manquantes and photos.chemin(cfg.dossier_photos, nom, jour).exists():
            bilan[nom] = DEJA_FAITE
            continue
        try:
            lignes = PHOTOGRAPHES[nom](cfg, jour)
            if not lignes:
                if nom in VIDE_POSSIBLE:
                    bilan[nom] = 0
                    continue
                raise ValueError("réponse vide")
            photos.ecrire(cfg.dossier_photos, nom, jour, lignes)
            bilan[nom] = len(lignes)
        except Exception as erreur:  # noqa: BLE001 : une source en panne ne bloque pas les autres
            bilan[nom] = f"ERREUR {type(erreur).__name__}: {erreur}"
    return bilan
