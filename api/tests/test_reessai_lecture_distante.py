"""Une panne passagère de GitHub ne rougit plus un contrôle requis (#4064).

Le 25/12/2026, un 503 de raw.githubusercontent.com a rougi « Tests Python (pytest) » : la
lecture n'était tentée qu'une fois. Une panne se réessaie ; épuisée, elle rend INCONNU (2) et
nomme GitHub, jamais un vert ; une réponse (404, étiquette absente) ne se réessaie pas.
"""

from __future__ import annotations

import io
import pathlib
import sys
import urllib.error

import pytest

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "api" / "scripts"), str(RACINE / "scripts" / "ci")]
import check_versions_en_circulation as cv  # noqa: E402
import reessai  # noqa: E402

URL = "https://exemple.test/x"


def _http(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(URL, code, "Backend.max_conn reached", {}, None)


@pytest.fixture()
def distant(monkeypatch):
    """Un serveur qui rend, dans l'ordre, chaque réponse de `suite` ; les attentes relevées."""

    class Distant:
        suite: list = []
        appels = 0
        attentes: list = []

        def __call__(self, *_a, **_k):
            self.appels += 1
            r = self.suite[min(self.appels, len(self.suite)) - 1]
            if isinstance(r, Exception):
                raise r
            return io.BytesIO(r) if isinstance(r, bytes) else r

    d = Distant()
    d.attentes = []
    monkeypatch.setattr(cv.urllib.request, "urlopen", d)
    monkeypatch.setattr(reessai.time, "sleep", d.attentes.append)
    return d


@pytest.mark.parametrize("panne", [_http(503), _http(429), urllib.error.URLError("reset")])
def test_une_panne_passagere_se_reessaie(distant, panne):
    distant.suite = [panne, panne, b"contenu"]
    assert cv._lire(URL) == "contenu"
    assert distant.attentes == list(reessai.PAUSES_S[:2])
    assert distant.attentes == sorted(set(distant.attentes)), "l'attente croît"


def test_une_panne_qui_dure_rend_inconnu_et_nomme_github(distant, monkeypatch, capsys):
    distant.suite = [_http(503)]
    monkeypatch.setattr(cv, "etiquettes", lambda app: cv._lire(URL))
    monkeypatch.setattr(cv.sys, "argv", ["x"])
    assert cv.main() == 2
    sortie = capsys.readouterr().out
    assert "INCONNU — GitHub en panne après 4 essais" in sortie and "OK —" not in sortie
    assert distant.appels == reessai.ESSAIS == 4


def test_une_reponse_ne_se_reessaie_pas(distant):
    distant.suite = [_http(404)]
    with pytest.raises(cv.Inconnu, match="404"):
        cv._lire(URL)
    assert distant.appels == 1


def test_git_distant_reessaie_la_panne_pas_l_etiquette_absente(distant, monkeypatch):
    monkeypatch.setattr(cv, "_git", distant)
    distant.suite = [cv.Inconnu("git ls-remote : HTTP 503"), "abc\trefs/tags/v1.0.0"]
    assert cv.etiquettes("app") == {"v1.0.0": "abc"}
    distant.appels, distant.suite = 0, [cv.Inconnu("fatal: couldn't find remote ref refs/tags/v9")]
    with pytest.raises(cv.Inconnu, match="GitHub"):
        cv._git_distant("fetch", "origin", "refs/tags/v9")
    assert distant.appels == 1
