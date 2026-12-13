"""Une erreur de l'assistant IA levée en refus se lit dans la langue de la réponse (#3307).

Le pendant HTTP de `test_refus_des_exceptions.py` : une demande vide à l'assistant de
rédaction est refusée avant tout appel au modèle (`assistant_description.preparer`).
"""

from __future__ import annotations

import pytest

from app.models.core import RoleUtilisateur
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`


@pytest.mark.parametrize(
    "langue, attendu",
    [
        ("fr", "Rien à retravailler : le titre et la description sont vides."),
        ("en", "Nothing to rework: the title and the description are empty."),
    ],
)
def test_une_demande_vide_se_refuse_dans_la_langue(moteur, langue, attendu):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    reponse = http.post("/assistant/description", json={"entite": "affaire", "titre": " "})
    assert reponse.status_code == 400, reponse.text
    assert reponse.json()["detail"] == attendu
