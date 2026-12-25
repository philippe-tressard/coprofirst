"""Un fournisseur d'identité logiciel : Google ou Apple, clés et jetons compris (#3775).

Il répond aux trois lectures que fait `auth/oidc` — découverte, clés, échange du code — et
signe de VRAIS jetons RS256 : c'est `PyJWT` qui les vérifie, comme en production. Un test
fausse UNE chose à la fois (`fournisseur.change`) : la réponse qui passerait si le serveur
cessait de poser la question.
"""

from __future__ import annotations

import base64
import hashlib
import json
import time
from urllib.parse import parse_qs, urlsplit

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from app.config import get_settings
from tests.aides_httpx import FausseReponse, brancher

EMETTEURS = {"google": "https://accounts.google.com", "apple": "https://appleid.apple.com"}

#: Des identifiants d'essai — aucun n'existe chez Google ni chez Apple.
CLIENTS = {"google": "essai.client.exemple.test", "apple": "test.exemple.connexion"}


def cle_p8() -> tuple[str, object]:
    """La clé d'un compte Apple d'essai, telle que `.env` la porte, et sa clé publique."""
    privee = ec.generate_private_key(ec.SECP256R1())
    pem = privee.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    return base64.b64encode(pem).decode(), privee.public_key()


def _cle_publiee(privee, kid: str) -> dict:
    publiee = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(privee.public_key()))
    return publiee | {"kid": kid, "alg": "RS256", "use": "sig"}


class FauxFournisseur:
    """Google ET Apple : l'adresse appelée dit lequel répond."""

    def __init__(self, monkeypatch):
        self.privee = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.sujet, self.email = "sujet-essai-1", "camille@exemple.test"
        #: Ce qu'un test fausse dans la charge du jeton (`None` retire le champ).
        self.change: dict = {}
        #: La clé qui signe, si ce n'est pas celle qui est publiée.
        self.signe_avec = None
        self.algorithme = "RS256"
        #: Une réponse (ou une exception) rendue à toute requête, à la place des vraies.
        self.panne = None
        self.refus_du_code = None
        self._attendu: dict = {}
        self.appels = brancher(monkeypatch, self._repondre, asynchrone=False)
        s = get_settings()
        cle, self.publique_apple = cle_p8()
        for nom, valeur in {
            "google_client_id": CLIENTS["google"],
            "google_client_secret": "secret-essai",
            "apple_client_id": CLIENTS["apple"],
            "apple_id_cle": "CLEESSAI01",
            "apple_cle": cle,
        }.items():
            monkeypatch.setattr(s, nom, valeur)

    def _repondre(self, appel):
        if self.panne is not None:
            return self.panne
        code = "apple" if "apple" in urlsplit(appel.url).netloc else "google"
        emetteur = EMETTEURS[code]
        if appel.url.endswith("/.well-known/openid-configuration"):
            publie = {
                "issuer": emetteur,
                "authorization_endpoint": f"{emetteur}/autoriser",
                "token_endpoint": f"{emetteur}/jeton",
                "jwks_uri": f"{emetteur}/cles",
            }
            if code == "google":  # Apple n'annonce pas PKCE (relu le 25/12/2026)
                publie["code_challenge_methods_supported"] = ["plain", "S256"]
            return FausseReponse(publie)
        if appel.url.endswith("/cles"):
            return FausseReponse({"keys": [_cle_publiee(self.privee, "k1")]})
        if self.refus_du_code:
            return FausseReponse({"error": self.refus_du_code}, code=400)
        return self._echanger(code, appel.kwargs["data"])

    def _echanger(self, code: str, recu: dict):
        depart = self._attendu
        if "code_challenge" in depart:
            condense = hashlib.sha256(recu["code_verifier"].encode()).digest()
            attendu = base64.urlsafe_b64encode(condense).rstrip(b"=").decode()
            assert attendu == depart["code_challenge"], "PKCE : un autre vérificateur"
        assert recu["redirect_uri"] == depart["redirect_uri"]
        maintenant = int(time.time())
        charge = {
            "iss": EMETTEURS[code],
            "aud": CLIENTS[code],
            "sub": self.sujet,
            "email": self.email,
            "nonce": depart["nonce"],
            "iat": maintenant,
            "exp": maintenant + 600,
        } | self.change
        charge = {c: v for c, v in charge.items() if v is not None}
        jeton = jwt.encode(
            charge, self.signe_avec or self.privee, self.algorithme, headers={"kid": "k1"}
        )
        return FausseReponse({"id_token": jeton})

    def identifier(self, depart: dict) -> dict:
        """La personne s'identifie : du départ servi, ce que l'écran rapportera au retour."""
        lu = {c: v[0] for c, v in parse_qs(urlsplit(depart["adresse"]).query).items()}
        self._attendu = lu
        return {"etat": lu["state"], "code": "code-essai", "navigateur": depart["navigateur"]}


def entrer(http, faux: FauxFournisseur, fournisseur: str = "google", **fausse):
    """Le parcours d'entrée complet ; `fausse` remplace un champ du retour."""
    depart = http.post("/auth/identites/connexion/depart", json={"fournisseur": fournisseur})
    assert depart.status_code == 200, depart.text
    return http.post("/auth/identites/connexion", json=faux.identifier(depart.json()) | fausse)


def lier(http, faux: FauxFournisseur, mot_de_passe: str, fournisseur: str = "google"):
    """La liaison complète, depuis une session ouverte."""
    depart = http.post(
        "/auth/identites/liaison/depart",
        json={"fournisseur": fournisseur, "mot_de_passe": mot_de_passe},
    )
    assert depart.status_code == 200, depart.text
    return http.post("/auth/identites/liaison", json=faux.identifier(depart.json()))
