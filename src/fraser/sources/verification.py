"""Vérifie en quelques secondes que chaque source répond depuis la machine actuelle."""

from fraser.sources.http import client, obtenir

TESTS = {
    "Hugging Face": "https://huggingface.co/api/models?limit=1",
    "arXiv": "https://export.arxiv.org/api/query?search_query=cat:cs.AI&max_results=1",
    "GitHub": "https://api.github.com/search/repositories?q=topic:llm&per_page=1",
}


def verifier_sources() -> dict[str, str]:
    resultats = {}
    with client(timeout=60) as c:  # arXiv met parfois 30 s à répondre
        for nom, url in TESTS.items():
            try:
                obtenir(c, url, pause_s=3.0)
                resultats[nom] = "OK"
            except Exception as erreur:  # noqa: BLE001
                resultats[nom] = type(erreur).__name__
    return resultats
