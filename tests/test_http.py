import httpx
import pytest

from fraser.sources.http import obtenir


def _client(reponses):
    file = iter(reponses)

    def repondre(_requete):
        r = next(file)
        if isinstance(r, Exception):
            raise r
        return httpx.Response(r)

    return httpx.Client(transport=httpx.MockTransport(repondre))


def test_reessaie_apres_un_delai_depasse_puis_un_503():
    c = _client([httpx.ReadTimeout("lent"), 503, 200])
    assert obtenir(c, "https://x.test", pause_s=0).status_code == 200


def test_abandonne_apres_trois_essais():
    with pytest.raises(httpx.HTTPStatusError):
        obtenir(_client([503, 503, 503]), "https://x.test", pause_s=0)


def test_ne_reessaie_pas_une_erreur_definitive():
    with pytest.raises(httpx.HTTPStatusError):
        obtenir(_client([404, 200]), "https://x.test", pause_s=0)
