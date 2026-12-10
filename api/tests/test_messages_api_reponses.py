"""Les refus de l'API servis dans la langue de la réponse — par HTTP (#3297).

Le pendant servi de `test_messages_api.py` (le catalogue, lu sans base) : en français,
le `detail` est celui d'aujourd'hui, à l'octet, avec son `code` à côté ; l'anglais ne
vient que du CHOIX du compte, jamais de l'en-tête de l'appareil tant que le site et les
apps ne rendent pas l'anglais (`utils/langue.langue_des_reponses`).
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.models.core import RoleUtilisateur
from app.utils import messages_api
from tests.aides_http import base_http, client_http


def test_les_reponses_ne_suivent_pas_encore_l_appareil():
    """Sans choix du compte, le français : un navigateur anglais voit l'application
    d'aujourd'hui tant que le site et les apps ne rendent pas l'anglais (#3291, cadre)."""
    with base_http():
        r = TestClient(app).post(
            "/auth/login",
            json={"email": "personne@exemple.test", "password": "mauvais"},
            headers={"Accept-Language": "en-GB,en;q=0.9"},
        )
    assert r.status_code == 401
    assert r.json()["detail"] == "Email ou mot de passe incorrect."
    assert r.json()["code"] == messages_api.catalogue().par_phrase[r.json()["detail"]].code


def test_en_francais_le_detail_est_celui_d_aujourd_hui():
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.résident)
        r = http.get("/admin/utilisateurs")
    assert r.status_code == 403
    assert r.json()["detail"] == "Réservé au conseil syndical et à l'admin"
    assert set(r.json()) == {"detail", "code"}


def test_le_choix_anglais_du_compte_traduit_le_refus():
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.résident, langue="en")
        r = http.get("/admin/utilisateurs", headers={"Accept-Language": "fr"})
        introuvable = http.get("/sondages/987654")
    assert r.status_code == 403
    assert r.json() == {
        "detail": "Reserved for the co-owners' council and the admin",
        "code": "reserve_au_conseil_syndical_et_a_l_admin",
    }
    assert introuvable.status_code == 404
    assert introuvable.json()["detail"] == "Poll not found"
