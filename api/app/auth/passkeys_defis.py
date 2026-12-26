"""Les défis des passkeys : tirés pour UNE cérémonie, servis une fois (#3775).

## Pourquoi côté serveur

Une cérémonie WebAuthn signe un défi que le serveur a tiré. S'il ne le gardait pas —
un défi rendu au navigateur dans un jeton signé, par exemple —, une réponse captée se
rejouerait tant que le jeton vit. Ici le défi est une LIGNE : la servir la supprime,
et la même réponse présentée deux fois est refusée la seconde.

## Les règles

- **Un usage par défi** (`USAGES`) : un défi tiré pour enregistrer ne vaut pas pour se
  connecter, et un défi d'enregistrement ne vaut que pour le compte qui l'a demandé. Celui
  d'une connexion de l'app par le navigateur (#3905) porte le condensé de son secret.
- **Cinq minutes** (`DUREE`) : le temps de toucher le capteur, pas davantage.
- **Chaque tirage emporte les défis échus** (`purger_echus`) : la table ne grandit qu'à la
  cadence des tirages, que la limite de débit borne (`utils/limiter.LIMITE_DEFI_PASSKEY`).
  La purge quotidienne (`utils/maintenance`) emporte le dernier, qui resterait sans elle.

Le défi n'est pas un secret : seule la clé privée de l'appareil sait le signer. Il se
garde en clair, à la différence des jetons (`auth/empreinte_jeton`).
"""

from __future__ import annotations

import base64
import binascii
import json
import secrets
from datetime import datetime, timedelta
from typing import NamedTuple

from sqlalchemy import delete
from sqlmodel import Session, select

from app.models.passkeys import DefiPasskey
from app.utils import horloge

ENREGISTREMENT = "enregistrement"
CONNEXION = "connexion"
CONNEXION_APP = "connexion_app"
USAGES = frozenset({ENREGISTREMENT, CONNEXION, CONNEXION_APP})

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


class DefiServi(NamedTuple):
    """Ce qu'une ligne servie, donc supprimée, laisse à l'appelant."""

    octets: bytes
    condense_app: str | None


def purger_echus(session: Session, maintenant: datetime) -> int:
    """Supprime les défis échus. Ne valide pas la transaction."""
    return session.exec(delete(DefiPasskey).where(DefiPasskey.expire_le < maintenant)).rowcount or 0


def tirer(
    session: Session,
    usage: str,
    utilisateur_id: int | None = None,
    condense_app: str | None = None,
) -> bytes:
    """Tire un défi, l'écrit (sans committer) et emporte les défis échus."""
    if usage not in USAGES:
        raise ValueError(f"usage de défi inconnu : {usage}")
    maintenant = horloge.maintenant()
    purger_echus(session, maintenant)
    defi = secrets.token_bytes(32)
    session.add(
        DefiPasskey(
            defi=en_base64url(defi),
            usage=usage,
            utilisateur_id=utilisateur_id,
            condense_app=condense_app,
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
) -> DefiServi | None:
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
    return DefiServi(depuis_base64url(ligne.defi), ligne.condense_app)
