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
    assert ml["origine"] == "2"  # offre reprise d'un site partenaire
    assert lignes["201ABCD"]["entreprise"] == "EXEMPLE CONSEIL"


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


def test_une_offre_republiee_compte_une_fois(con):
    # l'offre 201ABCD est dans les deux photos (J1 et J2)
    n = con.execute("SELECT count(*) FROM ft_offres_uniques WHERE offre_id = '201ABCD'").fetchone()
    assert n == (1,)
    assert con.execute("SELECT count(DISTINCT jour) FROM ft_offres").fetchone() == (2,)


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
