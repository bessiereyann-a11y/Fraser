import httpx
import pytest
from conftest import J2, exemple

from fraser.core import emploi
from fraser.sources import francetravail


def _client(repondre):
    return httpx.Client(transport=httpx.MockTransport(repondre))


def test_normaliser_retire_les_doublons_entre_mots_cles():
    offres = exemple("ft_offres.json")["resultats"]
    brut = {"IA": offres, "machine learning": offres[1:2]}
    lignes = {l["offre_id"]: l for l in francetravail.normaliser(brut, J2)}
    assert len(lignes) == 3
    ml = lignes["201EFGH"]
    assert ml["mots_cles"] == ["IA", "machine learning"]
    assert ml["competences"] == ["Langage SQL", "Python"]
    assert ml["departement"] == "69"


def test_normaliser_ne_garde_que_les_champs_declares():
    # Accord France Travail : ni entreprise, ni salaire, ni lieu exact, ni texte de l'offre
    ligne = francetravail.normaliser({"IA": exemple("ft_offres.json")["resultats"]}, J2)[0]
    for champ in ("entreprise", "salaire", "lieu", "description", "origine"):
        assert champ not in ligne


def test_compter_ne_publie_que_des_totaux():
    offres = exemple("ft_offres.json")["resultats"]
    brut = {"IA": offres, "machine learning": offres[1:2]}
    comptes = francetravail.compter(francetravail.normaliser(brut, J2), J2)
    assert all(set(c) == {"jour", "dimension", "valeur", "nb_offres"} for c in comptes)
    cles = {(c["dimension"], c["valeur"]): c["nb_offres"] for c in comptes}
    assert cles[("tout", None)] == 3
    assert cles[("mot_cle", "IA")] == 3
    assert cles[("mot_cle", "machine learning")] == 1
    assert cles[("competence", "Langage SQL")] == 2
    assert cles[("alternance", "false")] == 2
    assert not any(c["valeur"] in ("201ABCD", "EXEMPLE CONSEIL") for c in comptes)


@pytest.mark.parametrize(
    "lieu, attendu",
    [
        ({"libelle": "75 - Paris 15e Arrondissement"}, "75"),
        ({"libelle": "2A - AJACCIO"}, "2A"),
        ({"libelle": "974 - ST DENIS"}, "974"),
        ({"libelle": "Ile-de-France", "codePostal": "97411"}, "974"),
        ({"libelle": "France", "codePostal": "20000"}, None),  # Corse : 2A ou 2B ?
        ({"libelle": "France"}, None),
    ],
)
def test_departement(lieu, attendu):
    assert francetravail.departement(lieu) == attendu


def test_rechercher_lit_toutes_les_pages():
    total = 320
    pages = []

    def repondre(requete):
        debut, fin = map(int, requete.url.params["range"].split("-"))
        pages.append((debut, fin))
        fin = min(fin, total - 1)
        corps = {"resultats": [{"id": str(i)} for i in range(debut, fin + 1)]}
        return httpx.Response(
            206, json=corps, headers={"Content-Range": f"offres {debut}-{fin}/{total}"}
        )

    with _client(repondre) as c:
        offres = francetravail.rechercher(c, {"motsCles": "IA"}, pause_s=0)
    assert len(offres) == total
    assert pages == [(0, 149), (150, 299), (300, 449)]


def test_rechercher_sans_resultat():
    with _client(lambda _r: httpx.Response(204)) as c:
        assert francetravail.rechercher(c, {"motsCles": "introuvable"}, pause_s=0) == []


def test_total_annonce():
    r = httpx.Response(206, headers={"Content-Range": "offres 0-0/41234"})
    assert francetravail.total_annonce(r) == 41234
    assert francetravail.total_annonce(httpx.Response(200)) is None


def test_sans_identifiants_message_clair():
    with (
        _client(lambda _r: httpx.Response(200)) as c,
        pytest.raises(francetravail.IdentifiantsManquants),
    ):
        francetravail.jeton(c, "", "")


def test_jeton():
    def repondre(requete):
        assert requete.url.params["realm"] == "/partenaire"
        assert b"grant_type=client_credentials" in requete.content
        return httpx.Response(200, json={"access_token": "abc", "expires_in": 1499})

    with _client(repondre) as c:
        assert francetravail.jeton(c, "id", "secret") == "abc"


def test_resume_et_part_des_offres_ia(con):
    r = emploi.resume(con)
    assert (r.jour, r.nb_offres_ia, r.total_offres) == (J2, 3, 1000)
    assert r.part_ia == pytest.approx(0.003)


def test_repartitions(con):
    assert emploi.repartition(con, "region") == [
        ("Auvergne-Rhône-Alpes", 1),
        ("La Réunion", 1),
        ("Île-de-France", 1),
    ]
    assert emploi.repartition(con, "competence")[0] == ("Langage SQL", 2)
    assert emploi.repartition(con, "contrat") == [("CDD", 2), ("CDI", 1)]
    assert emploi.repartition(con, "mot_cle") == [("IA", 3)]


def test_seule_la_derniere_photo_compte(con):
    # J1 n'a qu'une offre, J2 en a trois : le résumé lit J2
    assert con.execute("SELECT count(DISTINCT jour) FROM ft_comptes").fetchone() == (2,)
    assert emploi.repartition(con, "departement") == [("69", 1), ("75", 1), ("974", 1)]


def test_dimension_inconnue(con):
    with pytest.raises(ValueError):
        emploi.repartition(con, "entreprise")


def test_base_vide(tmp_path):
    from fraser.storage.db import connecter

    with connecter(tmp_path) as vide:
        assert emploi.resume(vide) is None
        assert emploi.repartition(vide, "metier") == []


def test_jeton_essaie_aussi_l_en_tete_basic():
    essais = []

    def repondre(requete):
        essais.append(requete.headers.get("Authorization", ""))
        if len(essais) == 1:
            return httpx.Response(400, json={"error": "invalid_client"})
        return httpx.Response(200, json={"access_token": "abc"})

    with _client(repondre) as c:
        assert francetravail.jeton(c, "id", "secret") == "abc"
    assert essais[0] == "" and essais[1].startswith("Basic ")


def test_recuperer_total_avec_un_vrai_client(monkeypatch):
    # Le jeton puis la recherche passent par le même client ouvert une seule fois
    def repondre(requete):
        if "access_token" in str(requete.url):
            return httpx.Response(200, json={"access_token": "abc"})
        assert requete.headers["Authorization"] == "Bearer abc"
        return httpx.Response(
            206, json={"resultats": []}, headers={"Content-Range": "offres 0-0/42"}
        )

    def faux_client(**kwargs):
        return httpx.Client(transport=httpx.MockTransport(repondre), **kwargs)

    monkeypatch.setattr(francetravail, "client", lambda entetes=None: faux_client(headers=entetes))
    assert francetravail.recuperer_total("PAR_id", "secret", 1) == 42
