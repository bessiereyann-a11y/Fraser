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


def test_arxiv_lit_le_format_atom():
    xml = exemple("arxiv_page.xml")
    assert arxiv.nombre_total(xml) == 2
    articles = arxiv.normaliser([xml, xml], J2, date(2026, 10, 14))  # page en double : dédoublonnée
    assert len(articles) == 2
    a = next(x for x in articles if x["arxiv_id"] == "2610.11111")
    assert a["titre"] == "Agents that Check Their Own SQL"
    assert a["categorie_principale"] == "cs.AI"
    assert a["categories"] == ["cs.AI", "cs.DB"]
    assert a["nb_auteurs"] == 2


def test_arxiv_requete_par_jour():
    q = arxiv.requete(["cs.AI", "cs.LG"], date(2026, 10, 14))
    assert q == "(cat:cs.AI OR cat:cs.LG) AND submittedDate:[202610140000 TO 202610142359]"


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
