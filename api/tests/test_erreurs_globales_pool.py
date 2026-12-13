"""Les gestionnaires d'erreur synchrones tournent dans le pool de fils (#3427).

`erreur_de_base` et `erreur_non_geree` sont des `def` depuis #3427 : Starlette les
exécute alors par `run_in_threadpool`. Dans ce fil, l'exception en cours n'existe
pas — `traceback.format_exc()` y rendrait `NoneType: None`, et le journal perdrait
la trace de chaque 500. Ce fichier tient ce que le journal et la réponse disent.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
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
