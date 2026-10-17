from datetime import date

from conftest import J2, exemple

from fraser.sources import arxiv, github, huggingface


def test_huggingface_fusionne_les_deux_classements(brut_hf):
    lignes = {l["modele"]: l for l in huggingface.normaliser(brut_hf, J2)}
    assert len(lignes) == 4  # DeepSeek apparaît dans les deux listes : une seule ligne
    ds = lignes["deepseek-ai/DeepSeek-V4"]
    assert (ds["rang_tendance"], ds["rang_telechargements"]) == (1, 2)
    assert ds["auteur"] == "deepseek-ai"
    assert lignes["gpt2"]["auteur"] is None  # ancien modèle sans préfixe de labo
    assert lignes["gpt2"]["rang_tendance"] is None


def test_arxiv_lit_le_flux_rss():
    articles = {a["arxiv_id"]: a for a in arxiv.normaliser(exemple("arxiv_rss.xml"), J2)}
    assert set(articles) == {"2610.11111", "2610.22222", "2501.00001"}
    a = articles["2610.11111"]
    assert a["titre"] == "Agents that Check Their Own SQL"
    assert a["jour_annonce"] == "2026-10-15"
    assert a["type_annonce"] == "new"
    assert a["categories"] == ["cs.AI", "cs.DB"]
    assert a["nb_auteurs"] == 2
    assert articles["2501.00001"]["type_annonce"] == "replace"


def test_arxiv_flux_vide_le_week_end():
    vide = '<?xml version="1.0"?><rss version="2.0"><channel><title>t</title></channel></rss>'
    assert arxiv.normaliser(vide, J2) == []


def test_arxiv_un_seul_flux_pour_toutes_les_categories():
    assert arxiv.url(["cs.AI", "cs.LG"]) == "https://rss.arxiv.org/rss/cs.AI+cs.LG"


def test_github_un_depot_trouve_deux_fois_reste_unique():
    brut = {
        "top:llm": exemple("github_recherche.json"),
        "top:deep-learning": exemple("github_recherche.json"),
    }
    lignes = github.normaliser(brut, J2)
    assert len(lignes) == 2
    assert lignes[0]["requetes"] == ["top:llm", "top:deep-learning"]
    assert lignes[0]["proprietaire"] == "ollama"


def test_github_requetes():
    q = github.requetes(["llm"], date(2026, 10, 16), 30)
    assert q == {"top:llm": "topic:llm", "nouveaux:llm": "topic:llm created:>=2026-09-16"}
