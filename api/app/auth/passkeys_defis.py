"""Les défis des passkeys : tirés pour UNE cérémonie, servis une fois (#3775).

## Pourquoi côté serveur

Une cérémonie WebAuthn signe un défi que le serveur a tiré. S'il ne le gardait pas —
un défi rendu au navigateur dans un jeton signé, par exemple —, une réponse captée se
rejouerait tant que le jeton vit. Ici le défi est une LIGNE : la servir la supprime,
et la même réponse présentée deux fois est refusée la seconde.

## Les règles

- **Un usage par défi** (`USAGES`) : un défi tiré pour enregistrer ne vaut pas pour se
  connecter, et un défi d'enregistrement ne vaut que pour le compte qui l'a demandé.
- **Cinq minutes** (`DUREE`) : le temps de toucher le capteur, pas davantage.
- **Aucune tâche de purge** : chaque tirage emporte les défis échus. La table ne
  grandit donc qu'à la cadence des tirages, que la limite de débit borne
  (`utils/limiter.LIMITE_DEFI_PASSKEY`).

Le défi n'est pas un secret : seule la clé privée de l'appareil sait le signer. Il se
garde en clair, à la différence des jetons (`auth/empreinte_jeton`).
"""

from __future__ import annotations

import base64
import binascii
import json
import secrets
from datetime import timedelta

from sqlalchemy import delete
from sqlmodel import Session, select

from app.models.passkeys import DefiPasskey
from app.utils import horloge

ENREGISTREMENT = "enregistrement"
CONNEXION = "connexion"
USAGES = frozenset({ENREGISTREMENT, CONNEXION})

DUREE = timedelta(minutes=5)


def en_base64url(octets: bytes) -> str:
    """La forme sous laquelle WebAuthn échange ses octets : base64url, sans bourrage."""
    return base64.urlsafe_b64encode(octets).rstrip(b"=").decode("ascii")


def depuis_base64url(texte: str) -> bytes:
    """L'inverse de `en_base64url` — lève `ValueError` sur un texte qui n'en est pas."""
    try:
        return base64.urlsafe_b64decode(texte + "=" * (-len(texte) % 4))
    except (binascii.Error, UnicodeEncodeError) as erreur:
        raise ValueError("base64url illisible") from erreur


def tirer(session: Session, usage: str, utilisateur_id: int | None = None) -> bytes:
    """Tire un défi, l'écrit (sans committer) et emporte les défis échus."""
    if usage not in USAGES:
        raise ValueError(f"usage de défi inconnu : {usage}")
    maintenant = horloge.maintenant()
    session.exec(delete(DefiPasskey).where(DefiPasskey.expire_le < maintenant))
    defi = secrets.token_bytes(32)
    session.add(
        DefiPasskey(
            defi=en_base64url(defi),
            usage=usage,
            utilisateur_id=utilisateur_id,
            expire_le=maintenant + DUREE,
        )
    )
    return defi


def defi_signe(reponse: dict) -> str | None:
    """Le défi que la réponse de l'appareil dit avoir signé (`clientDataJSON`), ou
    `None` si elle est illisible. Il ne prouve rien : il sert à RETROUVER la ligne,
    et c'est la bibliothèque qui vérifie ensuite que la signature le couvre."""
    try:
        donnees = json.loads(depuis_base64url(reponse["response"]["clientDataJSON"]))
        defi = donnees["challenge"]
    except (KeyError, TypeError, ValueError):
        return None
    return defi if isinstance(defi, str) else None


def servir(
    session: Session, reponse: dict, usage: str, utilisateur_id: int | None = None
) -> bytes | None:
    """Rend le défi attendu pour cette réponse et le SUPPRIME, ou `None` s'il n'existe
    pas, a déjà servi, a expiré, ou a été tiré pour un autre usage ou un autre compte."""
    presente = defi_signe(reponse)
    if presente is None:
        return None
    ligne = session.exec(select(DefiPasskey).where(DefiPasskey.defi == presente)).first()
    if ligne is None:
        return None
    #  Servi ou refusé, il ne resservira pas : un défi présenté est consommé.
    session.delete(ligne)
    if (
        ligne.usage != usage
        or ligne.utilisateur_id != utilisateur_id
        or ligne.expire_le < horloge.maintenant()
    ):
        return None
    return depuis_base64url(ligne.defi)
