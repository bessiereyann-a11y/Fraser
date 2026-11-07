import gzip
from dataclasses import replace
from datetime import timedelta

from conftest import J2

from fraser import collecte, photos
from fraser.config import Config


def test_une_source_en_panne_ne_bloque_pas_les_autres(tmp_path, monkeypatch):
    def panne(_cfg, _jour):
        raise ConnectionError("hors ligne")

    monkeypatch.setitem(collecte.PHOTOGRAPHES, "huggingface", lambda _c, _j: [{"modele": "x/y"}])
    monkeypatch.setitem(collecte.PHOTOGRAPHES, "arxiv", lambda _c, _j: [])  # week-end
    monkeypatch.setitem(collecte.PHOTOGRAPHES, "github", panne)
    cfg = replace(Config(), dossier_photos=tmp_path)

    bilan = collecte.collecter(cfg, ["huggingface", "arxiv", "github"], jour=J2)

    assert bilan["huggingface"] == 1
    assert bilan["arxiv"] == 0
    assert bilan["github"].startswith("ERREUR ConnectionError")
    assert photos.jours_disponibles(tmp_path, "huggingface") == ["2026-10-16"]
    assert photos.jours_disponibles(tmp_path, "arxiv") == []


def test_une_source_vide_sans_raison_est_une_erreur(tmp_path, monkeypatch):
    monkeypatch.setitem(collecte.PHOTOGRAPHES, "github", lambda _c, _j: [])
    cfg = replace(Config(), dossier_photos=tmp_path)
    assert collecte.collecter(cfg, ["github"], J2)["github"] == "ERREUR ValueError: réponse vide"


def test_photo_identique_si_contenu_identique(tmp_path):
    lignes = [{"a": 1, "b": "é"}]
    f = photos.ecrire(tmp_path, "test", J2, lignes)
    premier = f.read_bytes()
    photos.ecrire(tmp_path, "test", J2, lignes)
    assert f.read_bytes() == premier  # pas de faux changement dans git
    assert photos.lire(f) == lignes


def test_la_ligne_de_commande_connait_toutes_les_sources():
    from fraser import cli

    assert cli.SOURCES == list(collecte.SOURCES)


def test_le_rattrapage_ne_refait_que_les_photos_absentes(tmp_path, monkeypatch):
    appels = []

    def photographe(nom):
        def f(_cfg, _jour):
            appels.append(nom)
            return [{"x": 1}]

        return f

    for nom in ("huggingface", "github"):
        monkeypatch.setitem(collecte.PHOTOGRAPHES, nom, photographe(nom))
    cfg = replace(Config(), dossier_photos=tmp_path)
    photos.ecrire(tmp_path, "huggingface", J2, [{"x": 0}])  # la nuit a marché pour Hugging Face

    bilan = collecte.collecter(cfg, ["huggingface", "github"], J2, manquantes=True)

    assert bilan == {"huggingface": collecte.DEJA_FAITE, "github": 1}
    assert appels == ["github"]


def test_offres_completes_seulement_dans_le_dossier_prive(tmp_path, monkeypatch):
    from conftest import exemple

    from fraser.sources import francetravail

    offres = exemple("ft_offres.json")["resultats"]
    monkeypatch.setattr(francetravail, "recuperer", lambda *_a: {"IA": offres, "LLM": offres[:1]})
    public, prive = tmp_path / "public", tmp_path / "prive"
    vieux = photos.ecrire(prive, "francetravail", J2 - timedelta(days=366), [{"a": 1}])
    recent = photos.ecrire(prive, "francetravail", J2 - timedelta(days=364), [{"a": 1}])
    cfg = replace(Config(), dossier_photos=public, dossier_brut=prive)

    assert collecte.collecter(cfg, ["francetravail"], J2)["francetravail"] > 0

    lignes = photos.lire(photos.chemin(prive, "francetravail", J2))
    assert len(lignes) == 3
    assert lignes[0]["mots_cles"] == ["IA", "LLM"]
    assert lignes[0]["offre"]["entreprise"] == {"nom": "EXEMPLE CONSEIL"}
    # Le dossier public ne contient que des totaux, jamais le texte d'une offre
    texte = photos.chemin(public, "francetravail", J2).read_bytes()
    assert b"EXEMPLE CONSEIL" not in gzip.decompress(texte)
    # 12 mois au plus
    assert not vieux.exists() and recent.exists()
