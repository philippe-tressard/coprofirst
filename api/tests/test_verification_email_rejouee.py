"""Un lien de vérification déjà servi ne dit pas « invalide » à qui l'a reçu.

POURQUOI CE TEST (29/09/2026) :

Un compte de test créé en production n'a jamais pu « valider » son adresse :
la page affichait en rouge « Lien de vérification invalide ou expiré. ». Le
journal de Caddy disait pourquoi — trois appels à `/api/auth/verifier-email`
avec le même jeton :

    17:10:10  Azure (Microsoft)   200   ← le scanner de la messagerie
    17:11:09  Cisco Umbrella      400
    17:12:01  le destinataire     400

Les messageries ouvrent les liens reçus dans un vrai navigateur, qui exécute la
page : le jeton, à usage unique, était consommé avant le premier clic humain.
L'adresse ÉTAIT vérifiée ; la page affirmait le contraire. Tout résident sur
Outlook ou Hotmail recevait ce message.

La classe : **un lien à usage unique rejoué par son destinataire légitime**. Ce
test éprouve le rejeu, et le cas zéro — un jeton inconnu reste refusé.
"""

import asyncio
import uuid
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi import BackgroundTasks, HTTPException
from sqlmodel import Session, select

from app.auth.empreinte_jeton import empreinte
from app.database import engine
from app.main import app
from app.models.core import EmailVerificationToken, Utilisateur
from app.routers.auth import verify_email
from app.utils import email, horloge
from app.utils.verification_adresse import emettre_verification_email
from tests.aides_base import compte
from tests.aides_compose import RACINE
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.conftest import requete_de_test


def _compte_et_lien(session, *, expire_dans=timedelta(hours=24)):
    user = compte(session, prefixe="rejeu", prenom="Test", nom="Rejeu", actif=False)
    brut = uuid.uuid4().hex
    session.add(
        EmailVerificationToken(
            user_id=user.id,
            token=empreinte(brut),
            expires_at=horloge.maintenant() + expire_dans,
        )
    )
    session.commit()
    return user, brut


def _verifier(session, brut):
    return verify_email(requete_de_test("/auth/verifier-email", "GET"), brut, session)


def test_le_second_passage_dit_deja_verifiee():
    """Le défaut exact : le scanner passe, puis le destinataire."""
    with Session(engine) as session:
        user, brut = _compte_et_lien(session)
        _verifier(session, brut)  # le scanner
        reponse = _verifier(session, brut)  # le destinataire
        session.refresh(user)

    assert user.email_verifie
    assert "déjà vérifiée" in reponse["message"]


def test_un_lien_expire_d_une_adresse_verifiee_ne_la_dement_pas():
    """Le destinataire qui revient au courriel le lendemain lit la vérité."""
    with Session(engine) as session:
        _user, brut = _compte_et_lien(session)
        _verifier(session, brut)
        evt = session.exec(
            select(EmailVerificationToken).where(EmailVerificationToken.token == empreinte(brut))
        ).one()
        evt.expires_at = horloge.maintenant() - timedelta(hours=1)
        session.add(evt)
        session.commit()
        reponse = _verifier(session, brut)

    assert "déjà vérifiée" in reponse["message"]


def test_un_lien_expire_non_servi_reste_refuse():
    """Ce que le correctif ne relâche pas : l'expiration d'une adresse NON vérifiée."""
    with Session(engine) as session:
        user, brut = _compte_et_lien(session, expire_dans=timedelta(hours=-1))
        with pytest.raises(HTTPException) as exc:
            _verifier(session, brut)
        session.refresh(user)

    assert exc.value.status_code == 400
    assert not user.email_verifie


def test_un_jeton_inconnu_reste_refuse():
    """Le cas zéro : « déjà vérifiée » ne se dit qu'au porteur d'un vrai lien."""
    with Session(engine) as session:
        with pytest.raises(HTTPException) as exc:
            _verifier(session, "jeton-que-personne-n-a-recu")

    assert exc.value.status_code == 400


def test_la_page_sert_le_lien_par_un_geste(moteur):
    """#4235 : le lien se sert par le bouton de la page, qui appelle le `POST`. L'ancienne
    lecture reste au contrat des apps en circulation, dépréciée : plus rien n'y mène."""
    http, _ = client_http(moteur, None)
    with Session(moteur) as session:
        user, brut = _compte_et_lien(session)
        ident = user.id
    r = http.post("/auth/verifier-email", json={"token": brut})
    assert (r.status_code, r.json()["message"]) == (200, "Adresse e-mail vérifiée avec succès.")
    with Session(moteur) as session:
        assert session.get(Utilisateur, ident).email_verifie
    assert (
        "déjà vérifiée" in http.post("/auth/verifier-email", json={"token": brut}).json()["message"]
    )
    assert http.post("/auth/verifier-email", json={"token": "inconnu"}).status_code == 400
    operations = app.openapi()["paths"]["/auth/verifier-email"]
    assert operations["get"]["deprecated"] and not operations["post"].get("deprecated")


@pytest.mark.parametrize("par", ["bouton", "page restée ouverte"])
@pytest.mark.parametrize("changement", [False, True])
def test_un_lien_deja_envoye_aboutit(moteur, monkeypatch, par, changement):
    """#4235 : ni l'adresse du lien ni son jeton ne changent. Un lien parti AVANT la page à
    bouton se sert par elle (`POST`), et par une page chargée avant elle (`GET`)."""
    envois: list[dict] = []
    monkeypatch.setattr(email, "send_email", lambda **champs: envois.append(champs))
    nouvelle = "nouvelle.adresse@exemple.test" if changement else None
    with Session(moteur) as session:
        user, _ = _compte_et_lien(session)
        ident = user.id
        taches = BackgroundTasks()
        emettre_verification_email(session, user, taches, nouvelle_adresse=nouvelle)
        asyncio.run(taches())
    lien = urlparse(envois[-1]["context"]["lien"])
    #  La page que le lien ouvre existe sous ce chemin, au site : `front/src/routes`.
    assert lien.path == "/auth/verifier-email"
    assert (RACINE / f"front/src/routes{lien.path}/+page.svelte").is_file()
    brut = parse_qs(lien.query)["token"][0]
    http, _ = client_http(moteur, None)
    reponse = (
        http.post(lien.path, json={"token": brut})
        if par == "bouton"
        else http.get(lien.path, params={"token": brut})
    )
    assert reponse.status_code == 200, reponse.text
    with Session(moteur) as session:
        lu = session.get(Utilisateur, ident)
        assert lu.email_verifie and (not nouvelle or lu.email == nouvelle)
