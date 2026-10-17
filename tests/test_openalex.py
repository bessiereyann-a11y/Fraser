from dataclasses import replace
from datetime import date

from conftest import J2, exemple

from fraser import collecte, photos
from fraser.config import Config
from fraser.core import classements as c
from fraser.sources import openalex
from fraser.storage.db import connecter


def test_arxiv_id_depuis_le_doi():
    assert openalex.arxiv_id("https://doi.org/10.48550/arXiv.2610.11111") == "2610.11111"
    assert openalex.arxiv_id(None) is None


def test_normaliser():
    fiches = exemple("openalex_works.json")["results"]
    lignes = {
        l["arxiv_id"]: l
        for l in openalex.normaliser(fiches, ["2610.11111", "2610.22222", "2610.99999"], J2)
    }
    a = lignes["2610.11111"]
    assert a["trouve"] and a["pays"] == ["FR", "US"]
    assert [i["nom"] for i in a["institutions"]] == ["Inria", "Google (United States)"]
    assert lignes["2610.22222"]["pays"] == []  # trouvé, mais sans affiliation pour l'instant
    assert lignes["2610.99999"]["trouve"] is False  # pas encore indexé par OpenAlex


def _arxiv(dossier, jour_annonce: date, ids: list[str]):
    lignes = [
        {
            "jour": jour_annonce.isoformat(),
            "jour_annonce": jour_annonce.isoformat(),
            "arxiv_id": i,
            "type_annonce": "new",
            "categories": ["cs.AI"],
        }
        for i in ids
    ]
    photos.ecrire(dossier, "arxiv", jour_annonce, lignes)


def test_articles_a_demander(tmp_path):
    jour = date(2026, 10, 20)
    _arxiv(tmp_path, date(2026, 10, 1), ["trop.vieux"])
    _arxiv(tmp_path, date(2026, 10, 10), ["deja.trouve", "pas.encore", "a.demander"])
    _arxiv(tmp_path, date(2026, 10, 18), ["trop.recent"])
    photos.ecrire(
        tmp_path,
        "openalex",
        date(2026, 10, 19),
        [
            {
                "jour": "2026-10-19",
                "arxiv_id": "deja.trouve",
                "trouve": True,
                "pays": [],
                "institutions": [],
            },
            {
                "jour": "2026-10-19",
                "arxiv_id": "pas.encore",
                "trouve": False,
                "pays": [],
                "institutions": [],
            },
        ],
    )
    cfg = replace(Config(), dossier_photos=tmp_path)
    assert collecte.a_demander_a_openalex(cfg, jour) == ["a.demander", "pas.encore"]


def test_pays_et_labos(tmp_path):
    _arxiv(tmp_path, J2, ["2610.11111", "2610.22222"])
    fiches = exemple("openalex_works.json")["results"]
    photos.ecrire(tmp_path, "openalex", J2, openalex.normaliser(fiches, ["2610.11111"], J2))
    with connecter(tmp_path) as con:
        assert c.pays_qui_publient(con) == [("FR", 1), ("US", 1)]
        assert c.labos_qui_publient(con)[0] == ("Google (United States)", "US", "company", 1)


def test_france_travail_en_veille(tmp_path, monkeypatch):
    monkeypatch.setitem(collecte.PHOTOGRAPHES, "francetravail", lambda _c, _j: 1 / 0)
    cfg = replace(Config(), dossier_photos=tmp_path)
    monkeypatch.setattr(Config, "sources", lambda _self: {"francetravail": {"actif": False}})
    bilan = collecte.collecter(cfg, ["francetravail", "francetravail_total"], J2)
    assert bilan == {"francetravail": "en veille", "francetravail_total": "en veille"}
