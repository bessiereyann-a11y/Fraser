"""Données de test : de vraies formes de réponses d'API, sans aucun appel réseau."""

import json
from datetime import date
from pathlib import Path

import pytest

from fraser import photos
from fraser.sources import (
    arxiv,
    francetravail,
    github,
    hf_papiers,
    huggingface,
    lmarena,
    recrutement,
)
from fraser.storage.db import connecter

EXEMPLES = Path(__file__).parent / "exemples"
J1, J2 = date(2026, 10, 9), date(2026, 10, 16)


def exemple(nom: str):
    texte = (EXEMPLES / nom).read_text(encoding="utf-8")
    return json.loads(texte) if nom.endswith(".json") else texte


@pytest.fixture
def brut_hf():
    return {
        "tendance": exemple("hf_tendance.json"),
        "telechargements": exemple("hf_telechargements.json"),
    }


@pytest.fixture
def brut_github():
    return {"top:llm": exemple("github_recherche.json")}


@pytest.fixture
def dossier(tmp_path, brut_hf, brut_github):
    """Deux photos à 7 jours d'écart : entre les deux, ollama gagne 3 000 étoiles."""
    lignes_hf = huggingface.normaliser(brut_hf, J2)
    photos.ecrire(tmp_path, "huggingface", J2, lignes_hf)
    anciennes = [dict(l, jour=J1.isoformat(), likes=l["likes"] - 100) for l in lignes_hf]
    photos.ecrire(tmp_path, "huggingface", J1, anciennes)

    lignes_gh = github.normaliser(brut_github, J2)
    photos.ecrire(tmp_path, "github", J2, lignes_gh)
    gains = {"ollama/ollama": 3000, "huggingface/transformers": 500}
    photos.ecrire(
        tmp_path,
        "github",
        J1,
        [dict(l, jour=J1.isoformat(), etoiles=l["etoiles"] - gains[l["depot"]]) for l in lignes_gh],
    )

    photos.ecrire(tmp_path, "arxiv", J2, arxiv.normaliser(exemple("arxiv_rss.xml"), J2))

    offres = exemple("ft_offres.json")["resultats"]
    ft = francetravail
    photos.ecrire(tmp_path, "francetravail", J2, ft.compter(ft.normaliser({"IA": offres}, J2), J2))
    photos.ecrire(
        tmp_path, "francetravail", J1, ft.compter(ft.normaliser({"IA": offres[:1]}, J1), J1)
    )
    photos.ecrire(
        tmp_path,
        "francetravail_total",
        J2,
        [{"jour": J2.isoformat(), "publiee_depuis_jours": 1, "total_offres": 1000}],
    )
    return tmp_path


@pytest.fixture
def con(dossier):
    with connecter(dossier) as c:
        yield c


COMPETENCES = {"Python": ["python"], "SQL": ["sql"], "LLM": ["llm", "large language model"]}


def reponses_ats() -> dict:
    """Une réponse par outil de recrutement, sous la forme rendue par recrutement.recuperer."""
    r = exemple("ats_reponses.json")
    return {
        "Anthropic": ({"ats": "greenhouse", "pays": "US"}, r["greenhouse"]),
        "Mistral AI": ({"ats": "lever_eu", "pays": "FR"}, r["lever"]),
        "OpenAI": ({"ats": "ashby", "pays": "US"}, r["ashby"]),
        "Hugging Face": ({"ats": "workable", "pays": "US"}, r["workable"]),
    }


@pytest.fixture
def con2(dossier):
    """Les photos communes, plus Daily Papers, LMArena et les offres des labos IA."""
    photos.ecrire(
        dossier,
        "hf_papiers",
        J2,
        hf_papiers.normaliser(exemple("hf_papiers.json"), J2, date(2026, 10, 15)),
    )
    photos.ecrire(dossier, "lmarena", J2, lmarena.normaliser(exemple("lmarena_lignes.json"), J2))
    photos.ecrire(
        dossier, "recrutement", J2, recrutement.normaliser(reponses_ats(), COMPETENCES, J2)
    )
    with connecter(dossier) as c2:
        yield c2
