"""Client HTTP commun à toutes les sources."""

import time

import httpx

ENTETES = {"User-Agent": "fraser/0.1 (projet personnel, donnees publiques)"}
A_REESSAYER = {429, 500, 502, 503, 504}


def client(timeout: float = 60.0, entetes: dict | None = None) -> httpx.Client:
    return httpx.Client(
        headers={**ENTETES, **(entetes or {})}, timeout=timeout, follow_redirects=True
    )


def obtenir(
    c: httpx.Client,
    url: str,
    params: dict | None = None,
    essais: int = 3,
    pause_s: float = 5.0,
    entetes: dict | None = None,
) -> httpx.Response:
    """GET avec nouvelles tentatives : les API publiques (arXiv surtout) sont souvent lentes."""
    for essai in range(1, essais + 1):
        try:
            r = c.get(url, params=params, headers=entetes)
            if r.status_code not in A_REESSAYER or essai == essais:
                r.raise_for_status()
                return r
        except httpx.TransportError:
            if essai == essais:
                raise
        time.sleep(pause_s * essai)
    raise AssertionError("inatteignable")
