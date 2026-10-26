"""Les offres des labos et start-up IA, lues dans les API publiques de leurs outils de recrutement."""

import httpx
from conftest import COMPETENCES, J2, reponses_ats

from fraser.core import emploi
from fraser.sources import recrutement
from fraser.storage.db import connecter


def _lignes():
    return {l["entreprise"]: l for l in recrutement.normaliser(reponses_ats(), COMPETENCES, J2)}


def test_les_quatre_outils_donnent_la_meme_forme_de_ligne():
    lignes = _lignes()
    assert set(lignes) == {"Anthropic", "Mistral AI", "OpenAI", "Hugging Face"}
    assert len({tuple(sorted(l)) for l in lignes.values()}) == 1  # mêmes colonnes partout
    assert all("texte" not in l for l in lignes.values())  # le texte n'est pas gardé


def test_greenhouse():
    a = _lignes()["Anthropic"]
    assert (a["offre_id"], a["equipe"], a["lieu"]) == (
        "4012345008",
        "Research",
        "San Francisco, CA",
    )
    assert a["publie_le"] == "2026-10-01T09:00:00-04:00"  # première publication, pas mise à jour
    # HTML échappé lu correctement ; « NoSQL » ne compte pas pour SQL
    assert a["competences"] == ["LLM", "Python"]
    assert a["en_france"] is False


def test_lever_dates_en_millisecondes_et_listes():
    m = _lignes()["Mistral AI"]
    assert m["publie_le"].startswith("2026-10-24")
    assert (m["contrat"], m["teletravail"], m["en_france"]) == ("Full-time", "hybrid", True)
    assert m["competences"] == ["Python", "SQL"]  # trouvées dans les listes du profil


def test_ashby_lieux_secondaires():
    o = _lignes()["OpenAI"]
    assert o["lieu"] == "London / Paris, France"
    assert o["en_france"] is True  # un des lieux est en France
    assert o["competences"] == ["LLM"]  # trouvé dans l'intitulé


def test_workable():
    h = _lignes()["Hugging Face"]
    assert (h["offre_id"], h["teletravail"], h["lieu"]) == (
        "ABC123",
        "remote",
        "New York, United States",
    )
    assert h["competences"] == []


def test_une_entreprise_injoignable_ne_bloque_pas_les_autres(monkeypatch):
    def repondre(requete: httpx.Request) -> httpx.Response:
        if "greenhouse" in requete.url.host:
            return httpx.Response(404)
        return httpx.Response(200, json=[])

    monkeypatch.setattr(
        recrutement, "client", lambda: httpx.Client(transport=httpx.MockTransport(repondre))
    )
    recruteurs = [
        {"entreprise": "A", "ats": "greenhouse", "identifiant": "a"},
        {"entreprise": "B", "ats": "lever", "identifiant": "b"},
    ]
    reponses, erreurs = recrutement.recuperer(recruteurs, pause_s=0)
    assert set(reponses) == {"B"}
    assert erreurs == {"A": "HTTP 404"}


def test_config_recruteurs_valide():
    from fraser.config import RACINE

    recruteurs = recrutement.lire_recruteurs(RACINE / "config" / "recruteurs.csv")
    assert len(recruteurs) >= 20
    noms = [r["entreprise"] for r in recruteurs]
    assert len(noms) == len(set(noms))


def test_ecran_emploi(con2):
    r = emploi.resume_recrutement(con2)
    assert (r.nb_offres, r.nb_entreprises, r.nb_en_france) == (4, 4, 2)
    assert r.nb_nouvelles_7j == 0  # une seule photo : rien n'est « nouveau »
    assert emploi.competences_demandees(con2, en_france=True) == [
        ("LLM", 1, 0.5),
        ("Python", 1, 0.5),
        ("SQL", 1, 0.5),
    ]
    assert emploi.recrutement_par_entreprise(con2)[0][1] == 1


def test_base_vide(tmp_path):
    with connecter(tmp_path) as vide:
        assert emploi.resume_recrutement(vide) is None
        assert emploi.entreprises_injoignables(vide) == []
