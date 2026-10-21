"""Vérifie que chaque source répond depuis la machine actuelle."""

import httpx

from fraser.config import charger_config
from fraser.sources import adzuna, francetravail
from fraser.sources.http import client, obtenir

IGNORE = "ignoré"

TESTS = {
    "Hugging Face": "https://huggingface.co/api/models?limit=1",
    "arXiv": "https://rss.arxiv.org/rss/cs.AI",
    "GitHub": "https://api.github.com/search/repositories?q=topic:llm&per_page=1",
    "OpenAlex": "https://api.openalex.org/works?filter=doi:10.48550/arxiv.1706.03762&select=id",
    "HF Daily Papers": "https://huggingface.co/api/daily_papers?limit=1",
    "LMArena": "https://huggingface.co/api/datasets/lmarena-ai/leaderboard-dataset/parquet",
}


def verifier_sources() -> dict[str, str]:
    resultats = {}
    jeton_github = charger_config().jeton_github
    with client(timeout=60) as c:  # arXiv met parfois 30 s à répondre
        for nom, url in TESTS.items():
            # Sans jeton, la recherche GitHub est limitée par adresse IP, et les machines de
            # GitHub Actions partagent leurs adresses : le test échoue au hasard (HTTP 403)
            entetes = (
                {"Authorization": f"Bearer {jeton_github}"}
                if nom == "GitHub" and jeton_github
                else {}
            )
            try:
                obtenir(c, url, entetes=entetes, pause_s=3.0)
                resultats[nom] = "OK"
            except httpx.HTTPStatusError as erreur:
                resultats[nom] = f"HTTP {erreur.response.status_code}"
            except Exception as erreur:  # noqa: BLE001
                resultats[nom] = type(erreur).__name__
    resultats["France Travail"] = _verifier_france_travail()
    resultats["Adzuna"] = _verifier_adzuna()
    return resultats


def _verifier_adzuna() -> str:
    cfg = charger_config()
    if not cfg.sources()["adzuna"].get("actif", True):
        return f"{IGNORE} (en veille dans config/sources.json)"
    if not (cfg.adzuna_id and cfg.adzuna_cle):
        return f"{IGNORE} (pas d'identifiants Adzuna dans .env)"
    try:
        adzuna.recuperer_total(cfg.adzuna_id, cfg.adzuna_cle, 1)
        return "OK"
    except httpx.HTTPStatusError as erreur:
        return f"HTTP {erreur.response.status_code} : {erreur.response.text[:300]}"
    except Exception as erreur:  # noqa: BLE001
        return type(erreur).__name__


def _verifier_france_travail() -> str:
    """Demande un jeton puis le nombre d'offres du jour : prouve que les identifiants marchent."""
    cfg = charger_config()
    if not cfg.sources()["francetravail"].get("actif", True):
        return f"{IGNORE} (en veille dans config/sources.json)"
    if not (cfg.france_travail_id and cfg.france_travail_secret):
        return f"{IGNORE} (pas d'identifiants France Travail dans .env)"
    try:
        francetravail.recuperer_total(cfg.france_travail_id, cfg.france_travail_secret, 1)
        return "OK"
    except httpx.HTTPStatusError as erreur:
        # Dit quelle étape échoue (jeton ou recherche) et pourquoi ; ne contient aucun secret
        r = erreur.response
        etape = "jeton" if "access_token" in str(r.url) else "recherche"
        message = f"HTTP {r.status_code} à l'étape {etape} : {r.text[:300]}"
        if not cfg.france_travail_id.startswith("PAR_"):
            # Les identifiants client France Travail commencent par « PAR_ »
            message += " (l'identifiant ne commence pas par PAR_ : codes inversés ?)"
        return message
    except Exception as erreur:  # noqa: BLE001
        return type(erreur).__name__
