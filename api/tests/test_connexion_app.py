"""La connexion de l'app par le navigateur : le parcours et ce qu'il refuse (#3905).

La règle est `specs/architecture/connexion-app-par-navigateur.md` : le navigateur remet une
PREUVE — un code de soixante secondes —, jamais une session, et ce code ne vaut que pour
l'app qui détient le secret dont il porte le condensé (PKCE).

- le parcours entier ouvre une session à l'app, et aucune au navigateur ;
- un défi de ce parcours ne vaut pas pour la connexion du site, ni l'inverse ;
- seule l'origine du site est admise : la voie native des apps a ses propres routes ;
- une session déjà ouverte ne donne pas de code ;
- ni la base ni le journal ne gardent le code ou le vérificateur en clair.

Ce qui invalide un code entre sa remise et son échange : `test_connexion_app_code.py`.
"""

from __future__ import annotations

import logging

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import inspect, text
from sqlmodel import Session, select

from app.auth import remise_app
from app.auth.jwt import hash_password
from app.auth.origines_apps import ORIGINES_ANDROID
from app.models.core import Utilisateur
from app.models.passkeys import DefiPasskey
from tests.aides_connexion_app import (
    EXPIREE,
    MOT_DE_PASSE,
    DemandeDeLApp,
    client,
    codes,
    compte_a_passkey,
    demander_le_code,
    echanger,
    modifier,
    obtenir_le_code,
    tirer_le_defi,
)
from tests.aides_http import connecter
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_passkeys import defi_de_connexion, origine


def test_le_parcours_entier_ouvre_la_session_de_l_app(moteur):
    identifiant, appareil = compte_a_passkey(moteur)
    demande, navigateur = DemandeDeLApp(), client()
    remise = demander_le_code(navigateur, appareil, demande)
    assert remise.status_code == 200, remise.text
    assert set(remise.json()) == {"code", "emetteur", "retour"}
    assert remise.json()["emetteur"] == origine()
    assert remise.json()["retour"] == remise_app.RETOUR == "https://coprofirst.fr/app/retour"

    telephone = client()
    r = echanger(telephone, remise.json()["code"], demande.verificateur)
    assert r.status_code == 200, r.text
    assert r.json()["id"] == identifiant
    assert telephone.get("/auth/me").json()["id"] == identifiant
    assert telephone.post("/auth/refresh").status_code == 200, "elle se renouvelle"


def test_un_compte_sans_mot_de_passe_se_connecte_dans_l_app(moteur):
    """Celui que Google ou Apple a créé (#3775) : la passkey est sa seule entrée dans l'app."""
    identifiant, appareil = compte_a_passkey(moteur)
    modifier(moteur, identifiant, hashed_password=None)
    demande, app_mobile = DemandeDeLApp(), client()
    code = obtenir_le_code(appareil, demande)
    assert echanger(app_mobile, code, demande.verificateur).status_code == 200
    assert app_mobile.get("/auth/me").json()["id"] == identifiant
    #  Un mot de passe posé entre le code et l'échange change le compte : le code ne vaut plus.
    code = obtenir_le_code(appareil, demande)
    modifier(moteur, identifiant, hashed_password=hash_password("Un-Premier-Essai-1"))
    assert echanger(client(), code, demande.verificateur).status_code == 401


def test_le_navigateur_n_a_jamais_de_session(moteur):
    _, appareil = compte_a_passkey(moteur)
    navigateur = client()
    r = demander_le_code(navigateur, appareil, DemandeDeLApp())
    assert r.status_code == 200 and "set-cookie" not in r.headers
    assert not navigateur.cookies
    assert navigateur.get("/auth/me").status_code == 401


def test_une_session_ouverte_ne_donne_aucun_code(moteur):
    _, appareil = compte_a_passkey(moteur)
    with Session(moteur) as s:
        email = s.exec(select(Utilisateur.email)).one()
    http = connecter(email, MOT_DE_PASSE)
    assert http.get("/auth/me").status_code == 200, "le témoin : la session est ouverte"
    tirer_le_defi(http, DemandeDeLApp())
    assert http.post("/auth/app/code", json={"reponse": {}}).status_code == 401
    assert codes(moteur) == []


def test_un_defi_du_site_ne_donne_pas_de_code(moteur):
    _, appareil = compte_a_passkey(moteur)
    http = client()
    reponse = appareil.presenter(defi_de_connexion(http))
    assert http.post("/auth/app/code", json={"reponse": reponse}).status_code == 401
    assert codes(moteur) == []


def test_un_defi_de_l_app_n_ouvre_pas_la_session_du_site(moteur):
    _, appareil = compte_a_passkey(moteur)
    http = client()
    reponse = appareil.presenter(tirer_le_defi(http, DemandeDeLApp()))
    assert http.post("/auth/passkeys/connexion", json={"reponse": reponse}).status_code == 401
    assert not http.cookies


def test_l_origine_d_une_app_n_est_pas_admise_ici(moteur):
    _, appareil = compte_a_passkey(moteur)
    assert ORIGINES_ANDROID, "le témoin : la voie native en admet au moins une"
    for native in ORIGINES_ANDROID:
        r = demander_le_code(client(), appareil, DemandeDeLApp(), origine=native)
        assert r.status_code == 401
    assert codes(moteur) == []


def test_une_reponse_de_passkey_ne_donne_qu_un_code(moteur):
    _, appareil = compte_a_passkey(moteur)
    http = client()
    reponse = appareil.presenter(tirer_le_defi(http, DemandeDeLApp()))
    assert http.post("/auth/app/code", json={"reponse": reponse}).status_code == 200
    assert http.post("/auth/app/code", json={"reponse": reponse}).status_code == 401
    assert len(codes(moteur)) == 1


def test_une_reponse_refusee_consomme_le_defi(moteur):
    _, appareil = compte_a_passkey(moteur)
    http = client()
    options = tirer_le_defi(http, DemandeDeLApp())
    fausse = appareil.presenter(options, signer_avec=ec.generate_private_key(ec.SECP256R1()))
    assert http.post("/auth/app/code", json={"reponse": fausse}).status_code == 401
    bonne = appareil.presenter(options)
    assert http.post("/auth/app/code", json={"reponse": bonne}).status_code == 401
    assert codes(moteur) == []


@pytest.mark.parametrize("champ", ["actif", "email_verifie"])
def test_un_compte_ferme_n_a_pas_de_code(moteur, champ):
    identifiant, appareil = compte_a_passkey(moteur)
    modifier(moteur, identifiant, **{champ: False})
    assert demander_le_code(client(), appareil, DemandeDeLApp()).status_code == 403
    assert codes(moteur) == []


@pytest.mark.parametrize(
    "condense",
    ["", "a" * 42, "a" * 44, "a" * 42 + "=", "a" * 42 + "+", "a" * 42 + "é", "a" * 43 + "\n"],
)
def test_un_condense_mal_forme_est_refuse_avant_tout(moteur, condense):
    r = client().post("/auth/app/defi", json={"code_challenge": condense})
    assert r.status_code == 422
    with Session(moteur) as s:
        assert not s.exec(select(DefiPasskey)).all()


def test_sans_condense_aucun_defi(moteur):
    assert client().post("/auth/app/defi", json={}).status_code == 422


@pytest.mark.parametrize("verificateur", ["a" * 42, "a" * 129, "a" * 42 + "é", "a" * 42 + "/"])
def test_un_verificateur_mal_forme_ne_consomme_pas_le_code(moteur, verificateur):
    """Il ne vient pas de l'app : la RFC 7636 (§4.1) le dit impossible."""
    _, appareil = compte_a_passkey(moteur)
    demande = DemandeDeLApp()
    code = obtenir_le_code(appareil, demande)
    assert echanger(client(), code, verificateur).status_code == 422
    assert echanger(client(), code, demande.verificateur).status_code == 200


def test_un_code_inconnu_a_le_refus_unique(moteur):
    r = echanger(client(), "inconnu", DemandeDeLApp().verificateur)
    assert (r.status_code, r.json()["detail"]) == (401, EXPIREE)


def _toute_la_base(moteur) -> str:
    """Chaque valeur de chaque table : ce qu'une copie de la base donnerait à lire."""
    with moteur.connect() as c:
        tables = inspect(c).get_table_names()
        assert {"code_connexion_app", "defi_passkey"} <= set(tables), "le témoin"
        return "\n".join(str(c.execute(text(f'SELECT * FROM "{t}"')).all()) for t in tables)


def test_ni_la_base_ni_le_journal_ne_gardent_un_secret_en_clair(moteur, caplog):
    """Par tous les chemins : remise, échange, rejeu, vérificateur faux, corps refusé (422)."""
    _, appareil = compte_a_passkey(moteur)
    bonne, fausse = DemandeDeLApp(), DemandeDeLApp()
    long = "s" * 130
    with caplog.at_level(logging.DEBUG):
        code = obtenir_le_code(appareil, bonne)
        assert echanger(client(), code, long).status_code == 422
        assert echanger(client(), code, bonne.verificateur).status_code == 200
        assert echanger(client(), code, bonne.verificateur).status_code == 401
        autre = obtenir_le_code(appareil, fausse)
        assert echanger(client(), autre, DemandeDeLApp().verificateur).status_code == 401
    ecrit = _toute_la_base(moteur) + "\n" + caplog.text
    assert "code_app_rejoue" in caplog.text, "le témoin : le journal est bien lu"
    for secret in (code, autre, bonne.verificateur, fausse.verificateur, long):
        assert secret not in ecrit


def test_une_connexion_reussie_ne_s_ecrit_pas_au_journal_de_securite(moteur, caplog):
    """La politique de confidentialité n'y annonce que « les connexions refusées »."""
    _, appareil = compte_a_passkey(moteur)
    demande = DemandeDeLApp()
    caplog.clear()  # l'ajout de la passkey, lui, s'y écrit
    with caplog.at_level(logging.DEBUG, logger="securite"):
        code = obtenir_le_code(appareil, demande)
        assert echanger(client(), code, demande.verificateur).status_code == 200
        assert not [r for r in caplog.records if r.name == "securite"]
        echanger(client(), code, demande.verificateur)
    assert [r for r in caplog.records if r.name == "securite"], "le témoin : le rejeu s'y écrit"
