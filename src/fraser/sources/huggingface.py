"""Hugging Face Hub : les modèles IA les plus en vogue et les plus téléchargés.

API publique, sans clé : https://huggingface.co/api/models
Attention : `downloads` est un total sur 30 jours glissants, pas un cumul depuis la création.
Seuls `likes` est cumulatif. D'où l'intérêt de photographier chaque jour.
"""

from datetime import date

from fraser.sources.http import client

URL = "https://huggingface.co/api/models"


def _liste(tri: str, limite: int) -> list[dict]:
    with client() as c:
        r = c.get(URL, params={"sort": tri, "direction": -1, "limit": limite})
        r.raise_for_status()
        return r.json()


def recuperer(nb_tendance: int, nb_telechargements: int) -> dict[str, list[dict]]:
    return {
        "tendance": _liste("trendingScore", nb_tendance),
        "telechargements": _liste("downloads", nb_telechargements),
    }


def normaliser(brut: dict[str, list[dict]], jour: date) -> list[dict]:
    """Fusionne les deux classements : une ligne par modèle, avec ses deux rangs."""
    modeles: dict[str, dict] = {}
    for liste, champ_rang in (
        ("tendance", "rang_tendance"),
        ("telechargements", "rang_telechargements"),
    ):
        for rang, m in enumerate(brut.get(liste, []), start=1):
            ident = m.get("id") or m.get("modelId")
            if not ident:
                continue
            ligne = modeles.setdefault(
                ident,
                {
                    "jour": jour.isoformat(),
                    "modele": ident,
                    # Le labo est le préfixe de l'identifiant : « meta-llama/Llama-3 » -> « meta-llama »
                    "auteur": ident.split("/")[0] if "/" in ident else None,
                    "telechargements_30j": m.get("downloads"),
                    "likes": m.get("likes"),
                    "score_tendance": m.get("trendingScore"),
                    "tache": m.get("pipeline_tag"),
                    "bibliotheque": m.get("library_name"),
                    "cree_le": m.get("createdAt"),
                    "rang_tendance": None,
                    "rang_telechargements": None,
                },
            )
            ligne[champ_rang] = rang
    return list(modeles.values())
