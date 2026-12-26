"""Deux copropriétés sur une installation : le code de l'une ne vaut rien chez l'autre (#3905).

Leurs bases sont séparées, et le compte porte le même rang dans les deux : ce qui protège
est la copropriété SERVIE, jamais un identifiant (`contexte`). La règle est au §5 de
`specs/architecture/connexion-app-par-navigateur.md`.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.auth.jwt import hash_password
from app.main import app
from app.utils.limiter import limiter
from tests.aides_base import compte
from tests.aides_connexion_app import (
    EXPIREE,
    MOT_DE_PASSE,
    DemandeDeLApp,
    demander_le_code,
    echanger,
)
from tests.aides_coproprietes import ENTETE, client_par_entete, coproprietes_semees
from tests.aides_passkeys import Appareil, enregistrer, origine


def _un_compte(nom, session) -> str:
    u = compte(
        session, prefixe=nom, hashed_password=hash_password(MOT_DE_PASSE), email_verifie=True
    )
    session.commit()
    return u.email


@pytest.fixture(scope="module")
def semees(tmp_path_factory):
    with coproprietes_semees(tmp_path_factory.mktemp("app"), ("a", "b"), _un_compte) as rendues:
        yield rendues


@pytest.fixture()
def chez(semees, monkeypatch):
    """`chez(nom)` : un client neuf, servi par cette copropriété — et l'adresse du compte."""
    client_par_entete(monkeypatch, {nom: copro for nom, (copro, _) in semees.items()})

    def ouvrir(nom: str) -> tuple[TestClient, str]:
        http = TestClient(app, base_url="https://testserver", headers={ENTETE: nom})
        return http, semees[nom][1]

    yield ouvrir
    limiter.reset()


def _avec_une_passkey(chez, nom: str) -> Appareil:
    http, email = chez(nom)
    r = http.post("/auth/login", json={"email": email, "password": MOT_DE_PASSE})
    assert r.status_code == 200, r.text
    appareil = Appareil(origine())
    enregistrer(http, appareil, MOT_DE_PASSE)
    return appareil


def test_le_code_de_l_une_est_inconnu_de_l_autre(chez):
    appareil, demande = _avec_une_passkey(chez, "a"), DemandeDeLApp()
    r = demander_le_code(chez("a")[0], appareil, demande)
    assert r.status_code == 200, r.text
    code = r.json()["code"]
    chez_b = echanger(chez("b")[0], code, demande.verificateur)
    assert (chez_b.status_code, chez_b.json()["detail"]) == (401, EXPIREE)
    assert "set-cookie" not in chez_b.headers
    #  Témoin : le même code vaut chez A, et le refus de B ne l'a pas consommé.
    assert echanger(chez("a")[0], code, demande.verificateur).status_code == 200


def test_la_passkey_de_l_une_ne_donne_pas_de_code_chez_l_autre(chez):
    appareil = _avec_une_passkey(chez, "a")
    assert demander_le_code(chez("b")[0], appareil, DemandeDeLApp()).status_code == 401
