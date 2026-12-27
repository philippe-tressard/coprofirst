"""Un nouveau mot de passe a une longueur maximale, jugée avant toute analyse.

Elle vaut à la POSE — inscription, réinitialisation, changement — par la porte unique
`verifier_robustesse`. Un compte existant se connecte avec le mot de passe qu'il a.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from sqlmodel import Session, select

from app.auth.jwt import hash_password
from app.models.core import Utilisateur
from app.utils import mots_de_passe
from app.utils.mots_de_passe import LONGUEUR_MAX_MOT_DE_PASSE, verifier_robustesse
from tests.aides_base import compte
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`

REFUS = f"Le mot de passe ne doit pas dépasser {LONGUEUR_MAX_MOT_DE_PASSE} caractères."
ADRESSE = "longueur@exemple.test"


def _phrase(longueur: int) -> str:
    return ("Abricot-Lune-88 " * (longueur // 16 + 1))[:longueur]


def test_la_borne_est_le_dernier_mot_de_passe_admis():
    verifier_robustesse(_phrase(LONGUEUR_MAX_MOT_DE_PASSE))
    with pytest.raises(HTTPException) as refus:
        verifier_robustesse(_phrase(LONGUEUR_MAX_MOT_DE_PASSE + 1))
    assert (refus.value.status_code, refus.value.detail) == (400, REFUS)


@pytest.mark.parametrize("public", [False, True])
def test_un_mot_de_passe_trop_long_n_est_pas_analyse(monkeypatch, public):
    def _interdit(*_a, **_k):
        raise AssertionError("analysé malgré sa longueur")

    monkeypatch.setattr(mots_de_passe, "est_courant", _interdit)
    monkeypatch.setattr(mots_de_passe.re, "search", _interdit)
    with pytest.raises(HTTPException) as refus:
        verifier_robustesse(_phrase(LONGUEUR_MAX_MOT_DE_PASSE + 1), public=public)
    assert refus.value.detail == REFUS


@pytest.mark.parametrize(
    ("langue", "attendu"),
    [
        ("fr", REFUS),
        ("en", f"The password must not exceed {LONGUEUR_MAX_MOT_DE_PASSE} characters."),
    ],
)
def test_l_inscription_refuse_dans_la_langue_et_n_ecrit_rien(moteur, langue, attendu):
    http, _ = client_http(moteur, None)
    reponse = http.post(
        "/auth/register",
        headers={"Accept-Language": langue},
        json={
            "nom": "Durand",
            "prenom": "Zoé",
            "email": ADRESSE,
            "password": _phrase(LONGUEUR_MAX_MOT_DE_PASSE + 1),
            "consentement_rgpd": True,
        },
    )
    assert (reponse.status_code, reponse.json()["detail"]) == (400, attendu)
    with Session(moteur) as session:
        assert session.exec(select(Utilisateur).where(Utilisateur.email == ADRESSE)).all() == []


def test_un_compte_au_mot_de_passe_plus_long_se_connecte(moteur):
    ancien = _phrase(LONGUEUR_MAX_MOT_DE_PASSE + 60)
    with Session(moteur) as session:
        compte(session, email=ADRESSE, hashed_password=hash_password(ancien), email_verifie=True)
        session.commit()
    http, _ = client_http(moteur, None)
    reponse = http.post("/auth/login", json={"email": ADRESSE, "password": ancien})
    assert reponse.status_code == 200, reponse.text
