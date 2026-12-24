"""Les gestionnaires d'erreur synchrones tournent dans le pool de fils (#3427).

`erreur_de_base` et `erreur_non_geree` sont des `def` depuis #3427 : Starlette les
exécute alors par `run_in_threadpool`. Dans ce fil, l'exception en cours n'existe
pas — `traceback.format_exc()` y rendrait `NoneType: None`, et le journal perdrait
la trace de chaque 500. Ce fichier tient ce que le journal et la réponse disent.
"""

from __future__ import annotations

import logging

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app import erreurs_globales


def _client() -> TestClient:
    app = FastAPI()
    erreurs_globales.installer(app)

    @app.get("/panne")
    def panne():
        raise ValueError("canari-3427")

    @app.get("/base")
    def base():
        raise OperationalError("select 1", {}, Exception("connexion coupée"))

    lien = APIRouter(prefix="/lien")

    @lien.get("/{jeton}/panne")
    def panne_du_lien(jeton: str):
        raise ValueError("canari-3427")

    @lien.get("/{jeton}/base")
    def base_du_lien(jeton: str):
        raise OperationalError("select 1", {}, Exception("connexion coupée"))

    paquet = APIRouter(prefix="/paquet")
    paquet.include_router(lien)
    app.include_router(paquet)

    return TestClient(app, raise_server_exceptions=False)


def test_un_500_journalise_la_trace_de_l_exception(caplog):
    with caplog.at_level(logging.ERROR, logger="hostachy.api"):
        reponse = _client().get("/panne")
    assert reponse.status_code == 500
    assert "detail" in reponse.json()
    journal = "\n".join(r.getMessage() for r in caplog.records)
    assert "ValueError: canari-3427" in journal, journal
    assert "Traceback" in journal and "NoneType: None" not in journal, journal


def test_une_base_injoignable_rend_503(caplog):
    with caplog.at_level(logging.ERROR, logger="hostachy.api"):
        reponse = _client().get("/base")
    assert reponse.status_code == 503
    assert "connexion coupée" in "\n".join(r.getMessage() for r in caplog.records)


@pytest.mark.parametrize("panne", ["panne", "base"])
def test_le_journal_dit_le_gabarit_jamais_le_chemin_recu(caplog, panne):
    """🔴 Une adresse porte un jeton (`/points-conseil/lien/{jeton}`) : la panne d'une
    telle route l'écrivait en clair au journal, gardé trente jours (#3900, #3945)."""
    with caplog.at_level(logging.ERROR, logger="hostachy.api"):
        _client().get(f"/paquet/lien/jeton-secret/{panne}?courriel=resident@exemple.test")
    journal = "\n".join(r.getMessage() for r in caplog.records if r.name == "hostachy.api")
    assert f"GET /paquet/lien/{{jeton}}/{panne}" in journal, journal
    assert "jeton-secret" not in journal and "exemple.test" not in journal
