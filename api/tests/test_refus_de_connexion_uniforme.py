"""Une adresse inconnue et un mot de passe faux se refusent de la même façon, au même prix.

Le refus d'un compte absent — ou sans mot de passe — passe par une épreuve de mot de passe à vide
(`auth/jwt.eprouver_dans_le_vide`). On vérifie l'APPEL, jamais une durée : une mesure de temps
échouerait au hasard d'une machine chargée.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.auth import jwt
from app.auth.jwt import hash_password
from app.models.core import RoleUtilisateur
from tests.aides_base import compte
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

MOT_DE_PASSE = "Essai-Uniforme-1"
ROUTES = {
    "/auth/login": "password",
    "/auth/passkeys/secours": "mot_de_passe",
}


@pytest.fixture()
def epreuves(monkeypatch) -> list[int]:
    """Le nombre de fois où un secret a été haché, sur un compte ou à vide."""
    faites: list[int] = []
    for nom in ("verify", "verify_and_update", "dummy_verify"):
        reelle = getattr(jwt.pwd_context, nom)

        def comptee(*args, _reelle=reelle, **kwargs):
            faites.append(1)
            return _reelle(*args, **kwargs)

        monkeypatch.setattr(jwt.pwd_context, nom, comptee)
    return faites


@pytest.mark.parametrize("route, champ", ROUTES.items())
def test_les_trois_refus_sont_les_memes(moteur, epreuves, route, champ):
    with Session(moteur) as s:
        connu = compte(s, prefixe="connu", hashed_password=hash_password(MOT_DE_PASSE)).email
        sans = compte(s, prefixe="sans", hashed_password=None).email
    http, _ = client_http(moteur, None)
    vus = []
    for adresse in (connu, sans, "personne@exemple.test"):
        epreuves.clear()
        r = http.post(route, json={"email": adresse, champ: "Pas-Le-Bon-1"})
        assert r.status_code == 401, r.text
        vus.append((r.json(), bool(epreuves)))
    assert vus[0] == vus[1] == vus[2]
    assert vus[0][1], "aucun secret éprouvé : le contrôle ne mesure rien"


def test_la_bonne_paire_ouvre_toujours(moteur):
    with Session(moteur) as s:
        adresse = compte(
            s, prefixe="ouvre", hashed_password=hash_password(MOT_DE_PASSE), email_verifie=True
        ).email
    http, _ = client_http(moteur, None)
    r = http.post("/auth/login", json={"email": adresse, "password": MOT_DE_PASSE})
    assert r.status_code == 200, r.text
    assert RoleUtilisateur.résident.value in r.json()["roles"]
