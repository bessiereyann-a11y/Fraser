"""Client HTTP commun à toutes les sources."""

import httpx

ENTETES = {"User-Agent": "fraser/0.1 (projet personnel, donnees publiques)"}


def client(timeout: float = 60.0, entetes: dict | None = None) -> httpx.Client:
    return httpx.Client(
        headers={**ENTETES, **(entetes or {})}, timeout=timeout, follow_redirects=True
    )
