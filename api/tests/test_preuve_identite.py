"""Un compte sans mot de passe est un compte comme un autre (#3775, lot 2).

`Utilisateur.hashed_password` a toujours été facultatif, mais personne n'en était privé :
l'empreinte des jetons et les quatre gestes qui redemandent le mot de passe levaient une
erreur interne dès qu'il manquait. Avant d'ouvrir des comptes par Google ou Apple :

- sa session s'ouvre, se lit et se renouvelle ;
- poser un mot de passe la ferme, comme en changer ;
- aucun des quatre gestes ne s'ouvre à une saisie vide : refus, avec la marche à suivre ;
- la connexion par mot de passe le refuse comme une adresse inconnue.

L'empreinte d'un compte QUI A un mot de passe ne bouge pas : `test_jeton_revocable.py`
(la génération zéro) le tient — sinon la mise en production déconnecterait tout le monde.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi import Response
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.auth.empreinte_jeton import empreinte
from app.auth.jwt import empreinte_du_compte, hash_password
from app.auth.preuve_identite import SANS_MOT_DE_PASSE
from app.auth.session_ouverte import ouvrir_session
from app.main import app
from app.models.core import PasswordResetToken, Utilisateur
from app.utils import horloge
from app.utils.mots_de_passe import IDENTIFIANTS_INCORRECTS, poser_mot_de_passe
from tests.aides_base import compte
from tests.aides_http import connecter
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_sources import appelants

ADRESSE = "https://testserver"

#: Les gestes qui redemandent le mot de passe : méthode, route, corps — la saisie VIDE
#: (une espace pour la suppression, dont le schéma refuse déjà le vide).
GESTES = {
    "mot de passe": (
        "POST",
        "/auth/change-password",
        {"mot_de_passe_actuel": "", "nouveau_mot_de_passe": "Neuf-Robuste-1"},
    ),
    "passkey": ("POST", "/auth/passkeys/defi", {"mot_de_passe": ""}),
    "adresse": (
        "PATCH",
        "/auth/me",
        {"email": "nouvelle@exemple.test", "mot_de_passe_actuel": ""},
    ),
    "suppression": ("POST", "/auth/demande-suppression", {"mot_de_passe": " "}),
}


def _connecte_sans_mot_de_passe(moteur) -> tuple[TestClient, int]:
    """Une VRAIE session d'un compte sans mot de passe : les cookies qu'`ouvrir_session` pose."""
    http = TestClient(app, base_url=ADRESSE)
    with Session(moteur) as s:
        user = compte(s, prefixe="sansmdp", hashed_password=None, email_verifie=True)
        identifiant, reponse = user.id, Response()
        ouvrir_session(s, user, reponse)
    for entete in reponse.headers.getlist("set-cookie"):
        nom, valeur = entete.split(";", 1)[0].split("=", 1)
        http.cookies.set(nom, valeur)
    return http, identifiant


def test_sa_session_se_lit_et_se_renouvelle(moteur):
    http, identifiant = _connecte_sans_mot_de_passe(moteur)
    lu = http.get("/auth/me")
    assert lu.status_code == 200, lu.text
    assert lu.json()["id"] == identifiant
    #  L'écran offre alors d'en choisir un, au lieu de le redemander.
    assert lu.json()["sans_mot_de_passe"] is True
    assert http.post("/auth/refresh").status_code == 200
    assert http.get("/auth/me").status_code == 200


def test_poser_un_mot_de_passe_ferme_sa_session(moteur):
    http, identifiant = _connecte_sans_mot_de_passe(moteur)
    with Session(moteur) as s:
        poser_mot_de_passe(s, s.get(Utilisateur, identifiant), "Neuf-Robuste-1")
        s.commit()
    assert http.get("/auth/me").status_code == 401


def test_mot_de_passe_oublie_lui_en_pose_un(moteur):
    """La marche à suivre que le refus indique mène quelque part : le geste s'ouvre ensuite."""
    http, identifiant = _connecte_sans_mot_de_passe(moteur)
    with Session(moteur) as s:
        email = s.get(Utilisateur, identifiant).email
        s.add(
            PasswordResetToken(
                user_id=identifiant,
                token=empreinte("jeton-d-essai"),
                expires_at=horloge.maintenant() + timedelta(hours=1),
            )
        )
        s.commit()
    pose = http.post(
        "/auth/reinitialiser-mot-de-passe",
        json={"token": "jeton-d-essai", "nouveau_mot_de_passe": "Neuf-Robuste-1"},
    )
    assert pose.status_code == 204, pose.text
    http = connecter(email, "Neuf-Robuste-1")
    r = http.post("/auth/passkeys/defi", json={"mot_de_passe": "Neuf-Robuste-1"})
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("geste", GESTES)
def test_aucun_geste_ne_s_ouvre_a_une_saisie_vide(moteur, geste):
    http, _ = _connecte_sans_mot_de_passe(moteur)
    methode, route, corps = GESTES[geste]
    r = http.request(methode, route, json=corps)
    assert r.status_code == 400, r.text
    assert r.json()["detail"] == SANS_MOT_DE_PASSE


def test_la_connexion_par_mot_de_passe_le_refuse_comme_une_adresse_inconnue(moteur):
    with Session(moteur) as s:
        email = compte(s, prefixe="sansmdp", hashed_password=None, email_verifie=True).email
    r = TestClient(app).post("/auth/login", json={"email": email, "password": ""})
    assert (r.status_code, r.json()["detail"]) == (401, IDENTIFIANTS_INCORRECTS)


def test_l_empreinte_distingue_l_absence_d_un_mot_de_passe():
    condense = hash_password("Un-Robuste-1")
    assert empreinte_du_compte(None) != empreinte_du_compte(condense)
    assert empreinte_du_compte(None, 1) != empreinte_du_compte(None)


def test_l_epreuve_du_mot_de_passe_n_a_qu_une_porte():
    """Une cinquième copie de l'épreuve oublierait le compte sans mot de passe."""
    admis = {
        "auth/preuve_identite.py",  # la porte
        "routers/auth_passkeys.py",  # le lien de secours : personne n'est connecté
        "utils/mots_de_passe.py",  # « est-ce l'ancien ? », jamais une épreuve
    }
    assert {module for module, _ in appelants("verify_password")} == admis
