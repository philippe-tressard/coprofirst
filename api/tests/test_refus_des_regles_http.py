"""Un motif rendu par une règle se lit dans la langue de la réponse, par HTTP (#3307).

Le pendant de `test_refus_des_regles.py`, qui lit le dépôt sans base. Ici, un refus réel :
se masquer soi-même (`utils/masquage.motif_de_refus`), et en français rien ne change.
"""

from __future__ import annotations

import pytest

from app.models.core import RoleUtilisateur
from app.utils import messages_api
from tests.aides_http import base_http, client_http


@pytest.fixture()
def moteur():
    with base_http() as m:
        yield m


@pytest.mark.parametrize(
    "langue, attendu",
    [("fr", "On ne se masque pas soi-même."), ("en", "You cannot hide yourself.")],
)
def test_se_masquer_soi_meme_se_refuse_dans_la_langue(moteur, langue, attendu):
    http, ident = client_http(moteur, RoleUtilisateur.propriétaire, langue=langue)
    reponse = http.post("/masquages", json={"auteur_id": ident})
    assert reponse.status_code == 422, reponse.text
    assert reponse.json()["detail"] == attendu


def test_un_gabarit_de_regle_garde_ses_valeurs():
    """Le niveau calculé reste dans la phrase traduite."""
    francais = "L'arborescence s'arrête au niveau 4 : ce geste poserait un périmètre au niveau 5."
    assert messages_api.traduire(francais, "en")[0] == (
        "The tree stops at level 4: this would place a scope at level 5."
    )
