"""Collecte : prend la photo du jour de chaque source et l'écrit sur disque.

Chaque source est isolée : si l'une tombe en panne, les autres sont quand même photographiées.
"""

from collections.abc import Callable
from datetime import UTC, date, datetime

from fraser import photos
from fraser.config import Config
from fraser.sources import arxiv, francetravail, github, huggingface

SOURCES = ("huggingface", "arxiv", "github", "francetravail", "francetravail_total")
# Sources qui peuvent légitimement ne rien renvoyer (arXiv n'annonce rien le week-end)
VIDE_POSSIBLE = {"arxiv"}


def aujourd_hui() -> date:
    return datetime.now(UTC).date()


def _photo_huggingface(cfg: Config, jour: date) -> list[dict]:
    r = cfg.sources()["huggingface"]
    return huggingface.normaliser(
        huggingface.recuperer(r["nb_tendance"], r["nb_telechargements"]), jour
    )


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


PHOTOGRAPHES: dict[str, Callable[[Config, date], list[dict]]] = {
    "huggingface": _photo_huggingface,
    "arxiv": _photo_arxiv,
    "github": _photo_github,
    "francetravail": _photo_francetravail,
    "francetravail_total": _photo_francetravail_total,
}


def collecter(cfg: Config, sources: list[str] | None = None, jour: date | None = None) -> dict:
    """Renvoie, pour chaque source, le nombre de lignes photographiées ou le message d'erreur."""
    jour = jour or aujourd_hui()
    bilan: dict[str, int | str] = {}
    for nom in sources or SOURCES:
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
