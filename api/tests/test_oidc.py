"""Le protocole avec Google et Apple, et l'adresse de retour de l'installation (#3775, lot 2).

`auth/oidc` rend un sujet PROUVÉ, ou refuse. Chaque cas fausse une seule chose dans la
réponse du fournisseur : c'est la vérification que le code cesserait de faire.
"""

from __future__ import annotations

import time
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import contexte
from app.auth import oidc
from app.config import get_settings
from app.main import app
from app.utils.push.apns import EQUIPE
from tests.aides_httpx import FausseReponse
from tests.aides_oidc import CLIENTS, FauxFournisseur

ETAT, NONCE, VERIFICATEUR = "principale.etat", "nonce-essai", "verificateur-essai"


@pytest.fixture
def faux(monkeypatch):
    return FauxFournisseur(monkeypatch)


def _partir(faux, code="google") -> dict:
    adresse = oidc.adresse_de_depart(oidc.fournisseur_servi(code), ETAT, NONCE, VERIFICATEUR)
    faux.identifier({"adresse": adresse, "navigateur": ""})
    return {c: v[0] for c, v in parse_qs(urlsplit(adresse).query).items()}


def _prouver(code="google") -> oidc.Identite:
    return oidc.identite_prouvee(oidc.fournisseur_servi(code), "code", NONCE, VERIFICATEUR)


@pytest.mark.parametrize("code", ["google", "apple"])
def test_le_depart_demande_le_minimum(faux, code):
    lu = _partir(faux, code)
    assert lu["scope"] == "openid email" and lu["response_type"] == "code"
    assert (lu["state"], lu["nonce"], lu["client_id"]) == (ETAT, NONCE, CLIENTS[code])
    assert lu["redirect_uri"] == get_settings().origin.rstrip("/") + oidc.CHEMIN_DU_RETOUR
    #  PKCE à qui l'annonce ; Apple exige le formulaire dès qu'on demande l'adresse.
    assert ("code_challenge" in lu) == (code == "google")
    assert lu.get("response_mode") == ("form_post" if code == "apple" else None)
    assert VERIFICATEUR not in str(lu)


@pytest.mark.parametrize("code", ["google", "apple"])
def test_un_jeton_juste_prouve_le_sujet(faux, code):
    _partir(faux, code)
    assert _prouver(code) == oidc.Identite(faux.sujet, faux.email)


def test_le_secret_d_apple_est_un_jeton_signe_et_court(faux):
    _partir(faux, "apple")
    _prouver("apple")
    recu = next(a.kwargs["data"] for a in faux.appels if a.methode == "post")
    charge = jwt.decode(
        recu["client_secret"],
        faux.publique_apple,
        algorithms=["ES256"],
        audience="https://appleid.apple.com",
    )
    assert (charge["iss"], charge["sub"]) == (EQUIPE, CLIENTS["apple"])
    assert charge["exp"] - charge["iat"] <= 600
    assert jwt.get_unverified_header(recu["client_secret"])["kid"] == "CLEESSAI01"


AUTRE_CLE = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.mark.parametrize(
    "change",
    [
        {"iss": "https://autre.exemple.test"},
        {"aud": "un-autre-client"},
        {"nonce": "celui d'une autre tentative"},
        {"nonce": None},
        {"exp": int(time.time()) - 3600},
        {"exp": None},
        {"sub": None},
        {"sub": ""},
    ],
)
def test_un_jeton_fausse_ne_prouve_rien(faux, change):
    _partir(faux)
    faux.change = change
    with pytest.raises(oidc.IdentiteRefusee):
        _prouver()


@pytest.mark.parametrize(
    ("cle", "algorithme"), [(AUTRE_CLE, "RS256"), ("x" * 32, "HS256"), (None, "RS512")]
)
def test_une_autre_signature_ne_prouve_rien(faux, cle, algorithme):
    """Une clé inconnue, un secret partagé, et la bonne clé sous une méthode non admise."""
    _partir(faux)
    faux.signe_avec, faux.algorithme = cle, algorithme
    with pytest.raises(oidc.IdentiteRefusee):
        _prouver()


def test_un_code_refuse_dit_son_motif_au_journal_seulement(faux):
    _partir(faux)
    faux.refus_du_code = "invalid_client"
    with pytest.raises(oidc.IdentiteRefusee, match="invalid_client"):
        _prouver()
    faux.refus_du_code = "un texte libre avec camille@exemple.test"
    with pytest.raises(oidc.IdentiteRefusee) as refus:
        _prouver()
    assert "camille" not in str(refus.value)


@pytest.mark.parametrize(
    "panne",
    [
        httpx.ConnectError("injoignable"),
        FausseReponse(code=503),
        FausseReponse(illisible=True),
        FausseReponse({"issuer": "https://autre.exemple.test"}),
        FausseReponse([]),
    ],
)
def test_un_fournisseur_en_panne_rend_502(faux, panne):
    fournisseur = oidc.fournisseur_servi("google")
    faux.panne = panne
    with pytest.raises(HTTPException) as refus:
        oidc.adresse_de_depart(fournisseur, ETAT, NONCE, VERIFICATEUR)
    assert (refus.value.status_code, refus.value.detail) == (502, oidc.INJOIGNABLE)


# ── L'adresse de retour ──────────────────────────────────────────────────────

RETOUR = oidc.CHEMIN_DU_RETOUR.removeprefix("/api")


def _revenir(methode: str, **champs):
    """Comme le navigateur : le POST d'Apple vient de son site, sans cookie."""
    http = TestClient(app, base_url="https://testserver", follow_redirects=False)
    envoi = {"params": champs} if methode == "get" else {"data": champs}
    envoi["headers"] = {"Origin": "https://appleid.apple.com"} if methode == "post" else {}
    return getattr(http, methode)(RETOUR, **envoi)


@pytest.mark.parametrize("methode", ["get", "post"])
def test_le_retour_renvoie_a_la_copropriete_de_l_etat(methode):
    copro = contexte.courante()
    r = _revenir(methode, state=f"{copro.identifiant}.abc", code="c/d")
    assert r.status_code == 303 and "set-cookie" not in r.headers
    lu = urlsplit(r.headers["location"])
    assert r.headers["location"].startswith(f"{copro.adresse.rstrip('/')}/auth/retour-identite#")
    #  Le code est dans le fragment, jamais dans l'adresse demandée au serveur.
    assert lu.query == "" and parse_qs(lu.fragment)["code"] == ["c/d"]


def test_un_identifiant_a_point_garde_sa_copropriete(monkeypatch):
    """Coupé au premier point, le retour chercherait « bel » et perdrait la personne."""
    lus = []
    monkeypatch.setattr(contexte, "par_identifiant", lambda i: lus.append(i) or contexte.courante())
    _revenir("get", state="bel.air.abc", code="c")
    assert lus == ["bel.air"]


@pytest.mark.parametrize(
    "etat", ["", "inconnue.abc", "https://pirate.exemple.test/.abc", "//pirate.exemple.test"]
)
def test_un_etat_inconnu_ne_choisit_pas_la_destination(etat):
    r = _revenir("get", state=etat, code="c")
    assert r.headers["location"] == get_settings().origin.rstrip("/") + "/auth/connexion"


def test_un_renoncement_revient_sans_code():
    r = _revenir("post", state=f"{contexte.courante().identifiant}.abc", error="user_cancelled")
    assert "code" not in r.headers["location"]
