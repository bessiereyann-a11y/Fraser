"""Les sources ajoutées en octobre 2026 : Daily Papers, LMArena, Adzuna, et les labos regroupés."""

from datetime import date

import httpx
import pytest
from conftest import J2, exemple

from fraser import photos
from fraser.core import classements as c
from fraser.core import emploi
from fraser.sources import adzuna, hf_papiers, lmarena
from fraser.storage.db import connecter


def test_daily_papers_photographie_la_veille():
    assert hf_papiers.jour_a_photographier(date(2026, 10, 21)) == date(2026, 10, 20)


def test_daily_papers_normaliser():
    lignes = hf_papiers.normaliser(exemple("hf_papiers.json"), J2, date(2026, 10, 15))
    assert [l["arxiv_id"] for l in lignes] == ["2610.11111", "2610.22222"]  # sans id : ignoré
    a = lignes[0]
    assert (a["rang"], a["votes"], a["nb_auteurs"]) == (1, 42, 2)
    assert a["organisation"] == "Mistral AI"
    assert a["jour_papiers"] == "2026-10-15"
    assert lignes[1]["titre"] == "Tiny Models, Big Benchmarks"
    assert lignes[1]["organisation"] is None


def test_lmarena_normaliser():
    lignes = lmarena.normaliser(exemple("lmarena_lignes.json"), J2)
    assert len(lignes) == 4
    assert lignes[0] == {
        "jour": "2026-10-16",
        "modele": "claude-opus-5",
        "organisation": "Anthropic",
        "licence": "Proprietary",
        "categorie": "overall",
        "rang": 1,
        "score": 1502.3,
        "score_bas": 1497.0,
        "score_haut": 1507.1,
        "nb_votes": 21034,
        "publie_le": "2026-10-14",
    }


def test_lmarena_colonnes_inattendues_donne_un_message_clair():
    with pytest.raises(ValueError, match="colonnes inattendues"):
        lmarena.normaliser([{"truc": 1}], J2)


def test_lmarena_date_convertie_en_texte():
    ligne = lmarena.normaliser([{"model_name": "x", "rating": 1.0, "date": date(2026, 10, 1)}], J2)
    assert ligne[0]["publie_le"] == "2026-10-01"


def test_adzuna_normaliser_retire_les_doublons_entre_mots_cles():
    offres = exemple("adzuna_recherche.json")["results"]
    lignes = {l["offre_id"]: l for l in adzuna.normaliser({"IA": offres, "LLM": offres[:1]}, J2)}
    assert set(lignes) == {"4123456789", "4999999999"}  # l'id numérique devient du texte
    a = lignes["4123456789"]
    assert a["mots_cles"] == ["IA", "LLM"]
    assert (a["region"], a["departement"]) == ("Auvergne-Rhône-Alpes", "Rhône")
    assert a["salaire_estime"] is False
    b = lignes["4999999999"]
    assert (b["region"], b["departement"]) == ("Ile-de-France", None)
    assert b["salaire_estime"] is True


def test_adzuna_sans_identifiants_message_clair():
    with pytest.raises(adzuna.IdentifiantsManquants):
        adzuna.recuperer_total("", "", 1)


def test_adzuna_recuperer_s_arrete_quand_la_page_n_est_pas_pleine(monkeypatch):
    appels = []

    def repondre(requete: httpx.Request) -> httpx.Response:
        appels.append(requete.url)
        return httpx.Response(200, json=exemple("adzuna_recherche.json"))

    monkeypatch.setattr(
        adzuna, "client", lambda: httpx.Client(transport=httpx.MockTransport(repondre))
    )
    brut = adzuna.recuperer("id", "cle", ["IA"], 1, pages_max=3, pause_s=0)
    assert len(brut["IA"]) == 2
    assert len(appels) == 1  # 2 offres < 50 : inutile de demander la page 2
    assert appels[0].params["what_phrase"] == "IA"
    assert appels[0].params["max_days_old"] == "1"


@pytest.fixture
def con2(dossier):
    """Les photos communes, plus Daily Papers, LMArena et Adzuna."""
    photos.ecrire(
        dossier,
        "hf_papiers",
        J2,
        hf_papiers.normaliser(exemple("hf_papiers.json"), J2, date(2026, 10, 15)),
    )
    photos.ecrire(dossier, "lmarena", J2, lmarena.normaliser(exemple("lmarena_lignes.json"), J2))
    offres = exemple("adzuna_recherche.json")["results"]
    photos.ecrire(dossier, "adzuna", J2, adzuna.normaliser({"IA": offres}, J2))
    photos.ecrire(
        dossier,
        "adzuna_total",
        J2,
        [{"jour": J2.isoformat(), "publiee_depuis_jours": 1, "total_offres": 200}],
    )
    with connecter(dossier) as c2:
        yield c2


def test_papiers_populaires(con2):
    assert [(p[0], p[2]) for p in c.papiers_populaires(con2)] == [
        ("2610.11111", 42),
        ("2610.22222", 7),
    ]


def test_arene_filtre_la_categorie(con2):
    assert [ligne[1] for ligne in c.arene(con2, "overall")] == [
        "claude-opus-5",
        "gemini-3-pro",
        "mistral-large-3",
    ]
    assert [ligne[1] for ligne in c.arene(con2, "french")] == ["mistral-large-3"]


def test_emploi_adzuna(con2):
    r = emploi.resume(con2, "adzuna")
    assert (r.nb_offres_ia, r.total_offres, r.part_ia) == (2, 200, 0.01)
    assert emploi.repartition(con2, "metier", source="adzuna") == [("Emplois Informatique", 2)]


def test_labos_regroupes_utilise_config_labos(con):
    # Les exemples contiennent sentence-transformers, deepseek-ai et mistralai, tous dans labos.csv
    labos = {l[0]: l for l in c.labos_regroupes(con)}
    assert labos["DeepSeek"][1:3] == ("CN", "createur")
    assert labos["Mistral AI"][1] == "FR"
    assert c.couverture_labos(con) == 1.0
    assert c.comptes_a_classer(con) == []


def test_un_compte_inconnu_est_a_classer(tmp_path):
    ligne = {"jour": J2.isoformat(), "modele": "inconnu-42/m", "auteur": "inconnu-42"}
    photos.ecrire(tmp_path, "huggingface", J2, [dict(ligne, telechargements_30j=10)])
    with connecter(tmp_path) as c3:
        assert c.comptes_a_classer(c3) == [("inconnu-42", 1, 10)]
        assert c.labos_regroupes(c3) == [("inconnu-42", None, "inconnu", 1, 10)]
        assert c.couverture_labos(c3) == 0.0


def test_labos_csv_sans_doublon_et_un_seul_genre_par_labo():
    from fraser.storage.db import FICHIER_LABOS

    lignes = [l.split(",") for l in FICHIER_LABOS.read_text(encoding="utf-8").splitlines()[1:]]
    comptes = [l[0] for l in lignes]
    assert len(comptes) == len(set(comptes))
    # Un labo n'a qu'un genre : sinon le classement le garderait ou l'écarterait au hasard
    genres: dict[str, set[str]] = {}
    for _compte, labo, _pays, genre in lignes:
        genres.setdefault(labo, set()).add(genre)
    assert {labo: g for labo, g in genres.items() if len(g) > 1} == {}


def test_articles_par_semaine(con):
    assert c.articles_par_semaine(con) == [(0, 2)]


def test_recap_de_la_semaine(con2):
    from fraser.core import semaine

    texte = semaine.rediger(con2)
    assert texte.startswith("# La course à l'IA, semaine du ")
    assert "`ollama/ollama` | +3 000" in texte
    assert "| 1 | claude-opus-5 | Anthropic | 1502 |" in texte
    assert "[Agents that Check Their Own SQL](https://arxiv.org/abs/2610.11111)" in texte
    assert "Adzuna : **2** offres IA et data" in texte
    assert "| 1 | Sentence Transformers |" in texte


def test_recap_base_vide(tmp_path):
    from fraser.core import semaine

    with connecter(tmp_path) as vide:
        assert semaine.PAS_ENCORE in semaine.rediger(vide)


def test_fichier_du_lundi(tmp_path):
    from fraser.core import semaine

    # Le mercredi 21/10/2026 appartient à la semaine du lundi 19/10
    assert semaine.fichier_du_lundi(tmp_path, date(2026, 10, 21)).name == "semaine-2026-10-19.md"
