"""PKCE (RFC 7636) : le condensé qui relie une demande au secret de qui l'a faite.

Deux emplois : le serveur est le CLIENT chez Google et Apple (`auth/oidc`), et celui qui
VÉRIFIE quand l'app se connecte par le navigateur (`auth/remise_app`). S256 seul : la méthode
`plain`, qui montre le secret, n'existe pas ici.
"""

from __future__ import annotations

import hashlib

from app.auth.passkeys_defis import en_base64url

#: Les formes de la RFC (§4.1, §4.2) : un condensé fait 43 caractères, un vérificateur 43 à 128.
FORME_CONDENSE = r"^[A-Za-z0-9_-]{43}$"
FORME_VERIFICATEUR = r"^[A-Za-z0-9._~-]{43,128}$"


def condense(verificateur: str) -> str:
    """Le `code_challenge` d'un `code_verifier`, par S256."""
    return en_base64url(hashlib.sha256(verificateur.encode("ascii")).digest())
