"""Le refus d'une limite de débit dit quoi faire, dans la langue de la personne."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded

from app import erreurs_globales, main
from app.utils import messages_api, tours


def _client() -> TestClient:
    app = FastAPI()
    app.state.limiter = limiteur = Limiter(key_func=lambda: "x")
    app.add_exception_handler(RateLimitExceeded, erreurs_globales.trop_de_requetes)

    @app.get("/")
    @limiteur.limit("1/minute")
    def lire(request: Request):
        return {}

    return TestClient(app)


def test_le_refus_porte_une_phrase_et_garde_la_cle_d_avant():
    client = _client()
    assert client.get("/").status_code == 200
    refus = client.get("/")
    assert refus.status_code == 429
    corps = refus.json()
    assert corps["detail"] == erreurs_globales.TROP_DE_REQUETES
    assert corps["code"] and corps["error"].startswith("Rate limit exceeded")


def test_l_application_s_en_sert():
    gestionnaire = main.app.exception_handlers[RateLimitExceeded]
    assert gestionnaire is erreurs_globales.trop_de_requetes


def test_les_refus_ont_leur_anglais():
    for phrase in (erreurs_globales.TROP_DE_REQUETES, tours.TROP_EN_MEME_TEMPS):
        anglais, code = messages_api.traduire(phrase, "en")
        assert code and anglais.startswith("Too many requests")
