"""Une limite de débit vaut pour la ROUTE, pas pour chaque adresse qu'elle sert (24/12/2026).

`utils/limiter` compte par visiteur et par route : les valeurs des constantes sont des
plafonds par minute d'usage d'une fonctionnalité. Éprouvé sur la vraie application, une
route dont l'adresse porte un paramètre.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.utils.limiter import LIMITE_SESSION
from tests.aides_http import base_http

PLAFOND = int(LIMITE_SESSION.split("/")[0])


@pytest.fixture(autouse=True)
def _base():
    with base_http():
        yield


def _visiteur(adresse: str) -> TestClient:
    #  Adresses de documentation (RFC 5737).
    return TestClient(app, client=(adresse, 40000))


def test_le_plafond_vaut_pour_toutes_les_adresses_d_une_route():
    client = _visiteur("192.0.2.71")
    codes = [client.get(f"/points-conseil/lien/inconnu-{i}").status_code for i in range(PLAFOND)]
    assert codes == [404] * PLAFOND, codes
    assert client.get("/points-conseil/lien/un-autre").status_code == 429


def test_une_autre_route_et_un_autre_visiteur_gardent_leur_compte():
    client = _visiteur("192.0.2.72")
    for i in range(PLAFOND + 1):
        client.get(f"/points-conseil/lien/inconnu-{i}")
    assert client.post("/points-conseil/lien/inconnu-0/valider").status_code == 404
    assert _visiteur("192.0.2.73").get("/points-conseil/lien/inconnu-0").status_code == 404
