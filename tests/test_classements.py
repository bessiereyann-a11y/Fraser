import os
import subprocess
import sys

from conftest import J1, J2

from fraser.core import classements as c
from fraser.storage.db import connecter


def test_historique(con):
    assert c.jours_photographies(con) == {
        "hf_modeles": 2,
        "hf_papiers": 0,
        "arxiv_articles": 1,
        "github_depots": 2,
        "lmarena": 0,
    }


def test_podium_suit_le_rang_tendance(con):
    podium = c.podium_modeles(con)
    assert [m[0] for m in podium] == ["deepseek-ai/DeepSeek-V4", "mistralai/Mistral-Small-4"]


def test_labos_ignore_les_modeles_sans_prefixe(con):
    noms = [l[0] for l in c.labos(con)]
    assert noms[0] == "sentence-transformers"
    assert None not in noms


def test_progression_des_etoiles(con):
    prog = c.progression(con, "etoiles", jours=7)
    assert [(p.nom, p.gain) for p in prog] == [
        ("ollama/ollama", 3000),
        ("huggingface/transformers", 500),
    ]
    assert (prog[0].depuis, prog[0].jusqu_a) == (J1, J2)


def test_progression_historique_trop_court_prend_la_plus_ancienne(con):
    # 30 jours demandés, on n'en a que 7 : on compare quand même avec la plus ancienne photo
    assert c.progression(con, "likes", jours=30)[0].gain == 100


def test_volume_arxiv(con):
    # la nouvelle version (« replace ») ne compte pas ; cs.DB compte via l'article multi-catégories
    assert sorted((cat, n) for _j, cat, n in c.volume_arxiv(con)) == [
        ("cs.AI", 1),
        ("cs.CV", 1),
        ("cs.DB", 1),
    ]


def test_base_vide_ne_plante_pas(tmp_path):
    with connecter(tmp_path) as vide:
        assert c.podium_modeles(vide) == []
        assert c.progression(vide, "etoiles") == []
        assert set(c.jours_photographies(vide).values()) == {0}
        assert c.labos_regroupes(vide) == []
        assert c.papiers_populaires(vide) == []
        assert c.arene(vide, "overall") == []
        assert c.articles_par_semaine(vide) == []


def test_calculs_de_dates_en_utc_quel_que_soit_le_fuseau_de_la_machine(dossier):
    # Un Mac à Paris et le serveur de GitHub doivent trouver le même chiffre (piège repéré par Yann).
    # DuckDB lit le fuseau de la machine au démarrage : on simule un Mac à Paris dans un autre processus.
    script = (
        "import sys; from pathlib import Path; from fraser.storage.db import connecter\n"
        "with connecter(Path(sys.argv[1])) as c:\n"
        "    print(c.sql(\"SELECT TIMESTAMPTZ '2026-09-16 23:40:00+00' \"\n"
        "                \">= DATE '2026-10-17' - INTERVAL 30 DAY\").fetchone()[0])"
    )
    env = dict(os.environ, TZ="Europe/Paris")
    sortie = subprocess.run(
        [sys.executable, "-c", script, str(dossier)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert sortie.returncode == 0, sortie.stderr
    # Créé le 16/09 à 23 h 40 UTC : plus de 30 jours avant le 17/10 à minuit UTC
    assert sortie.stdout.strip() == "False"
