"""L'app qui se connecte par le navigateur, côté tests (#3905).

Deux acteurs, comme en vrai : le NAVIGATEUR présente la passkey et reçoit un code, l'APP
l'échange contre sa session. Chacun a son client HTTP : ce que l'un reçoit en cookie,
l'autre ne l'a pas. La passkey vient de l'appareil logiciel d'`aides_passkeys`, et c'est
la bibliothèque qui la vérifie.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from dataclasses import dataclass, field

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth.jwt import hash_password
from app.main import app
from app.models.connexion_app import CodeConnexionApp
from app.models.core import Utilisateur
from tests.aides_base import compte
from tests.aides_http import connecter
from tests.aides_passkeys import Appareil, enregistrer, origine

MOT_DE_PASSE = "Connexion-App-Essai-1"
EXPIREE = "Cette connexion a expiré. Recommencez depuis l’app."


def client() -> TestClient:
    return TestClient(app, base_url="https://testserver")


@dataclass
class DemandeDeLApp:
    """Le secret que l'app garde (`code_verifier`), et le condensé qu'elle montre."""

    verificateur: str = field(default_factory=lambda: secrets.token_urlsafe(32))

    @property
    def condense(self) -> str:
        """RFC 7636 §4.2, écrit ici à part du code qu'il éprouve."""
        octets = hashlib.sha256(self.verificateur.encode("ascii")).digest()
        return base64.urlsafe_b64encode(octets).decode("ascii").rstrip("=")


def compte_a_passkey(moteur, **champs) -> tuple[int, Appareil]:
    """Un compte ouvert et l'appareil qui porte sa passkey."""
    with Session(moteur) as s:
        valeurs = {"hashed_password": hash_password(MOT_DE_PASSE), "email_verifie": True}
        u = compte(s, prefixe="connexion-app", **{**valeurs, **champs})
        identifiant, email = u.id, u.email
    appareil = Appareil(origine())
    enregistrer(connecter(email, MOT_DE_PASSE), appareil, MOT_DE_PASSE)
    return identifiant, appareil


def tirer_le_defi(http, demande: DemandeDeLApp) -> dict:
    r = http.post("/auth/app/defi", json={"code_challenge": demande.condense})
    assert r.status_code == 200, r.text
    return r.json()


def demander_le_code(http, appareil: Appareil, demande: DemandeDeLApp, **presenter):
    """La page : un défi lié à la demande, la passkey, puis le code — la réponse HTTP."""
    options = tirer_le_defi(http, demande)
    return http.post("/auth/app/code", json={"reponse": appareil.presenter(options, **presenter)})


def obtenir_le_code(appareil: Appareil, demande: DemandeDeLApp) -> str:
    r = demander_le_code(client(), appareil, demande)
    assert r.status_code == 200, r.text
    return r.json()["code"]


def echanger(http, code: str, verificateur: str):
    return http.post("/auth/app/session", json={"code": code, "code_verifier": verificateur})


def modifier(moteur, identifiant: int, **champs) -> None:
    """Change le compte en base, sans passer par un geste : la seule garde éprouvée est
    alors celle de l'échange, pas ce qu'un geste de l'application emporte avec lui."""
    with Session(moteur) as s:
        user = s.get(Utilisateur, identifiant)
        for nom, valeur in champs.items():
            setattr(user, nom, valeur)
        s.add(user)
        s.commit()


def codes(moteur) -> list[CodeConnexionApp]:
    with Session(moteur) as s:
        return list(s.exec(select(CodeConnexionApp)).all())
