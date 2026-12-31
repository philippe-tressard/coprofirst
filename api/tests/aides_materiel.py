"""Créer une fiche de matériel et y faire un geste, en membre du conseil (#4362, #4420)."""

from __future__ import annotations

import pytest

from app.models.core import RoleUtilisateur
from tests.aides_http import client_http

EXTERIEUR = {
    "fonction": "Jardinier",
    "nom": "Camille Exemple",
    "telephone": "0600000000",
    "courriel": "camille@exemple.test",
}


@pytest.fixture(name="conseil")
def conseil_fixture(moteur):
    http, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
    http.ident = ident
    return http


def creer_objet(http, **champs) -> dict:
    corps = {"nature": "cle", "libelle": "Local vélos", "rangement": "Boîte à clés", **champs}
    r = http.post("/materiel", json=corps)
    assert r.status_code == 201, r.text
    return r.json()


def faire_geste(http, chemin: str, attendu: int = 200, **corps) -> dict:
    r = http.post(f"/materiel/{chemin}", json=corps)
    assert r.status_code == attendu, r.text
    return r.json()
