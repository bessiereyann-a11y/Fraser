"""Vérifie en quelques secondes que chaque source répond depuis la machine actuelle."""

from fraser.sources.http import client

TESTS = {
    "Hugging Face": "https://huggingface.co/api/models?limit=1",
    "arXiv": "https://export.arxiv.org/api/query?search_query=cat:cs.AI&max_results=1",
    "GitHub": "https://api.github.com/search/repositories?q=topic:llm&per_page=1",
}


def verifier_sources() -> dict[str, str]:
    resultats = {}
    with client(timeout=20) as c:
        for nom, url in TESTS.items():
            try:
                r = c.get(url)
                resultats[nom] = "OK" if r.status_code == 200 else f"HTTP {r.status_code}"
            except Exception as erreur:  # noqa: BLE001
                resultats[nom] = type(erreur).__name__
    return resultats
