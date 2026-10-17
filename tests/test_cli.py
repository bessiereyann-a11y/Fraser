from fraser.cli import lire_requete


def test_requete_ecrite_directement():
    assert lire_requete("SELECT 1") == "SELECT 1"


def test_requete_lue_dans_un_fichier_sql(tmp_path):
    fichier = tmp_path / "exercice.sql"
    fichier.write_text("-- Mon exercice\nSELECT 42 AS reponse\n", encoding="utf-8")
    assert lire_requete(str(fichier)) == "-- Mon exercice\nSELECT 42 AS reponse\n"


def test_fichier_sql_introuvable_donne_un_message_clair(tmp_path):
    import pytest

    with pytest.raises(SystemExit, match="introuvable"):
        lire_requete(str(tmp_path / "absent.sql"))
