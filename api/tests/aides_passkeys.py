"""Un appareil LOGICIEL pour éprouver les passkeys de bout en bout (#3775).

Les tests ne simulent pas la bibliothèque : ils fabriquent les réponses qu'un vrai
appareil rendrait — clé P-256, données de l'authentificateur, signature — et les
présentent aux routes. C'est `webauthn` qui les vérifie, comme en production : un
contrôle que le serveur cesserait de faire (défi, origine, domaine, vérification de la
personne, signature) laisse passer la réponse faussée que chaque test lui tend.

Un `Appareil` garde ses passkeys comme un téléphone : `creer` en enregistre une pour
les options reçues, `presenter` signe un défi de connexion avec.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from dataclasses import dataclass, field

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from webauthn.helpers import encode_cbor

from app.auth.passkeys_defis import en_base64url

#: Les drapeaux des données de l'authentificateur (WebAuthn §6.1).
PRESENCE = 0x01
VERIFICATION = 0x04
CLE_JOINTE = 0x40


@dataclass
class _Cle:
    privee: ec.EllipticCurvePrivateKey
    identifiant: bytes
    poignee: bytes
    compteur: int = 0


@dataclass
class Appareil:
    """Un téléphone, un ordinateur — ce qui garde les clés privées."""

    origine: str
    #: `False` : l'appareil signe sans avoir vérifié la personne (ni visage, ni code).
    verifie_la_personne: bool = True
    #: `False` : le compteur de signatures reste à zéro, comme celui d'une passkey
    #: synchronisée entre appareils (trousseau iCloud, gestionnaire de Google).
    compte_les_signatures: bool = True
    cles: list[_Cle] = field(default_factory=list)

    def _donnees_client(self, nature: str, defi: str, origine: str | None = None) -> bytes:
        return json.dumps(
            {
                "type": nature,
                "challenge": defi,
                "origin": origine or self.origine,
                "crossOrigin": False,
            }
        ).encode()

    def _drapeaux(self, *plus: int) -> bytes:
        valeur = PRESENCE | (VERIFICATION if self.verifie_la_personne else 0)
        for drapeau in plus:
            valeur |= drapeau
        return bytes([valeur])

    def creer(
        self, options: dict, *, origine: str | None = None, identifiant: bytes | None = None
    ) -> dict:
        """La réponse de `navigator.credentials.create(options)`. `identifiant` : celui
        d'une passkey déjà créée, pour un appareil qui la présenterait deux fois."""
        cle = _Cle(
            privee=ec.generate_private_key(ec.SECP256R1()),
            identifiant=identifiant or secrets.token_bytes(16),
            poignee=options["user"]["id"].encode(),
        )
        self.cles.append(cle)
        nombres = cle.privee.public_key().public_numbers()
        cle_cose = encode_cbor(
            {
                1: 2,  # type : courbe elliptique
                3: -7,  # algorithme : ES256
                -1: 1,  # courbe : P-256
                -2: nombres.x.to_bytes(32, "big"),
                -3: nombres.y.to_bytes(32, "big"),
            }
        )
        donnees = (
            hashlib.sha256(options["rp"]["id"].encode()).digest()
            + self._drapeaux(CLE_JOINTE)
            + (0).to_bytes(4, "big")
            + bytes(16)  # AAGUID : aucun, l'attestation n'est pas demandée
            + len(cle.identifiant).to_bytes(2, "big")
            + cle.identifiant
            + cle_cose
        )
        attestation = encode_cbor({"fmt": "none", "attStmt": {}, "authData": donnees})
        return {
            "id": en_base64url(cle.identifiant),
            "rawId": en_base64url(cle.identifiant),
            "type": "public-key",
            "authenticatorAttachment": "platform",
            "clientExtensionResults": {},
            "response": {
                "clientDataJSON": en_base64url(
                    self._donnees_client("webauthn.create", options["challenge"], origine)
                ),
                "attestationObject": en_base64url(attestation),
                "transports": ["internal"],
            },
        }

    def presenter(
        self,
        options: dict,
        *,
        origine: str | None = None,
        cle: _Cle | None = None,
        signer_avec: ec.EllipticCurvePrivateKey | None = None,
    ) -> dict:
        """La réponse de `navigator.credentials.get(options)` — avec la dernière passkey
        créée, ou `cle`. `signer_avec` : une AUTRE clé privée, pour une signature fausse."""
        cle = cle or self.cles[-1]
        if self.compte_les_signatures:
            cle.compteur += 1
        donnees = (
            hashlib.sha256(options["rpId"].encode()).digest()
            + self._drapeaux()
            + cle.compteur.to_bytes(4, "big")
        )
        client = self._donnees_client("webauthn.get", options["challenge"], origine)
        signature = (signer_avec or cle.privee).sign(
            donnees + hashlib.sha256(client).digest(), ec.ECDSA(hashes.SHA256())
        )
        return {
            "id": en_base64url(cle.identifiant),
            "rawId": en_base64url(cle.identifiant),
            "type": "public-key",
            "authenticatorAttachment": "platform",
            "clientExtensionResults": {},
            "response": {
                "clientDataJSON": en_base64url(client),
                "authenticatorData": en_base64url(donnees),
                "signature": en_base64url(signature),
                "userHandle": cle.poignee.decode(),
            },
        }


# ── Les cérémonies par HTTP, pour les suites qui en ont besoin ───────────────


def origine() -> str:
    """L'origine que le serveur attend : celle de l'adresse servie dans les tests."""
    from urllib.parse import urlsplit

    from app.config import get_settings

    morceaux = urlsplit(get_settings().origin)
    return f"{morceaux.scheme}://{morceaux.netloc}"


def enregistrer(http, appareil: Appareil, mot_de_passe: str, libelle: str = "téléphone") -> dict:
    """Ajoute une passkey au compte de la session `http` — le mot de passe redemandé."""
    options = http.post("/auth/passkeys/defi", json={"mot_de_passe": mot_de_passe})
    assert options.status_code == 200, options.text
    r = http.post(
        "/auth/passkeys", json={"nom": libelle, "reponse": appareil.creer(options.json())}
    )
    assert r.status_code == 201, r.text
    return r.json()


def defi_de_connexion(http) -> dict:
    r = http.post("/auth/passkeys/connexion/defi")
    assert r.status_code == 200, r.text
    return r.json()


def entrer(http, appareil: Appareil):
    """Ouvre la session de `http` par la passkey que l'appareil présente."""
    return http.post(
        "/auth/passkeys/connexion", json={"reponse": appareil.presenter(defi_de_connexion(http))}
    )
