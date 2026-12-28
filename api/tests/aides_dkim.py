"""Une clé DKIM tirée pour les tests de l'authenticité d'un courriel (#2950).

`test_courriel_authenticite.py` et `test_courriel_delegation.py` portaient la même
fixture `cle`, au corps identique. Elle vit ici ; c'est une fixture : un fichier de
tests l'IMPORTE pour que pytest la trouve (même forme qu'`aides_fil.cs`).

Le faux DNS, la signature et la redirection scellée servent aussi à
`test_courriel_constat_scelle.py` (#4234).
"""

from __future__ import annotations

import base64

import dkim
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


@pytest.fixture(scope="module")
def cle() -> tuple[bytes, bytes]:
    """Une paire de clés tirée pour ce module — jamais écrite dans le dépôt.

    Rend `(clé privée PEM, enregistrement DNS « v=DKIM1 » qui publie la clé publique)`.
    """
    privee = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = privee.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    )
    publique = privee.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return pem, b"v=DKIM1; k=rsa; p=" + base64.b64encode(publique)


SELECTEUR = b"s1"


def dns(enregistrements: dict[bytes, bytes]):
    """Un faux DNS : le nom complet (`s1._domainkey.syndic.test.`) → la clé."""

    def txt(nom: bytes, timeout: int = 5) -> bytes | None:
        return enregistrements.get(nom)

    return txt


def signer(message: bytes, domaine: str, pem: bytes, **options) -> bytes:
    return dkim.sign(message, SELECTEUR, domaine.encode(), pem, **options) + message


# ── La redirection d'OVH : elle abîme le corps, et scelle (ARC) son constat ───

SELECTEUR_ARC = b"arc1"
#: La forme exacte de l'`ARC-Authentication-Results` qu'OVH a scellé le 28/09/2026
#: sur une réponse d'Orange — commentaires et `arc=none` compris.
CONSTAT_OVH = (
    "arc=none (no signatures found); "
    "dkim=pass (2048-bit rsa key sha256) header.d=syndic.test header.i=@syndic.test "
    "header.b=VCjE1XXA header.a=rsa-sha256 header.s=s1; "
    "dmarc=pass policy.published-domain-policy=quarantine (p=quarantine,sp=none) "
    "policy.policy-from=p header.from=syndic.test; "
    "spf=pass smtp.mailfrom=gestion@syndic.test smtp.helo=smtp.syndic.test"
)


def rediriger(brut: bytes, cle, *, scelleur="mail.ovh.net", constat=CONSTAT_OVH) -> bytes:
    """Ce que fait la redirection : abîmer le corps, puis sceller son constat."""
    abime = brut.replace(b"\r\n.", b"\r\n..")
    avec_constat = f"Authentication-Results: mx.{scelleur}; {constat}\r\n".encode() + abime
    jeu = dkim.arc_sign(
        avec_constat, SELECTEUR_ARC, scelleur.encode(), cle[0], f"mx.{scelleur}".encode()
    )
    return b"".join(jeu) + avec_constat


def dns_redirection(cle, scelleur="mail.ovh.net", signataire="syndic.test"):
    return dns(
        {
            SELECTEUR + b"._domainkey." + signataire.encode() + b".": cle[1],
            SELECTEUR_ARC + b"._domainkey." + scelleur.encode() + b".": cle[1],
        }
    )
