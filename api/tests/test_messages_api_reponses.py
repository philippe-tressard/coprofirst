"""Les refus de l'API servis dans la langue de la réponse — par HTTP (#3297).

Le pendant servi de `test_messages_api.py` (le catalogue, lu sans base) : en français,
le `detail` est celui d'aujourd'hui, à l'octet, avec son `code` à côté ; l'anglais vient
du CHOIX du compte, sinon de l'en-tête de l'appareil depuis que le site rend l'anglais à qui
n'a rien choisi (#3301, `utils/langue.langue_des_reponses`).
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.models.core import RoleUtilisateur
from app.utils import messages_api
from tests.aides_http import base_http, client_http


def test_sans_choix_les_reponses_suivent_l_appareil():
    """Sans choix du compte, la langue de l'appareil : un navigateur anglais reçoit ses
    refus en anglais, comme l'écran qui les montre (#3301) ; sans en-tête, le français
    d'aujourd'hui, à l'octet."""
    corps = {"email": "personne@exemple.test", "password": "mauvais"}
    with base_http():
        anglais = TestClient(app).post(
            "/auth/login", json=corps, headers={"Accept-Language": "en-GB,en;q=0.9"}
        )
        francais = TestClient(app).post("/auth/login", json=corps)
    assert anglais.status_code == francais.status_code == 401
    assert francais.json()["detail"] == "Email ou mot de passe incorrect."
    assert anglais.json()["code"] == francais.json()["code"]
    assert (
        anglais.json()["code"]
        == messages_api.catalogue().par_phrase[francais.json()["detail"]].code
    )
    assert anglais.json()["detail"] != francais.json()["detail"]


def test_le_choix_francais_du_compte_prime_sur_l_appareil():
    """Un compte qui a choisi le français le garde, même d'un appareil anglais (#3301)."""
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.résident, langue="fr")
        r = http.get("/admin/utilisateurs", headers={"Accept-Language": "en-GB,en;q=0.9"})
    assert r.status_code == 403
    assert r.json()["detail"] == "Réservé au conseil syndical et à l'admin"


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
