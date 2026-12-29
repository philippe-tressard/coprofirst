"""Ce qu'un courriel reçu peut coûter à vérifier (`courriel_authenticite`).

Chaque signature et chaque sceau d'un message se vérifie avec une clé lue dans le DNS de son
signataire, et leur nombre est celui que le message porte. Un vrai message en porte une ou
deux ; ces bornes en sont loin, et la signature qui compte — celle qui répond de
l'expéditeur — se vérifie la première : aucune ne peut l'évincer.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from typing import Any

from app import contexte

#: Les signatures vérifiées. Un message en porte une ou deux : son domaine, et le
#: prestataire qui l'envoie.
SIGNATURES_MAX = 5

#: Les sceaux de redirection (ARC) : un par serveur traversé. Au-delà, la chaîne ne se lit pas.
SCEAUX_MAX = 10

#: Le temps laissé aux clés d'UN message (s). Une clé se lit en quelques millisecondes, et
#: son serveur a cinq secondes pour répondre (`courriel_authenticite._DELAI_DNS`).
CLES_MAX_S = 20.0

#: Combien de temps un message dont une clé ne répond pas se reprend, relève après relève.
#: Une panne de DNS dure des minutes, au pire des heures.
REPRISE_MAX_S = 24 * 3600.0


#: Le motif d'un message dont les clés n'ont pas répondu à temps, écrit pour le conseil.
TROP_LONGUE = (
    "les clés publiques des signataires n'ont pas répondu à temps : la signature n'a pas pu "
    "être vérifiée"
)


class CouteTropCher(Exception):
    """Les clés de ce message ont épuisé leur temps : un verdict, pas un report."""


def cles_du_message(lire: Callable[..., bytes | None]) -> Callable[..., bytes | None]:
    """`lire`, chaque clé une seule fois, et plus aucune passé `CLES_MAX_S`."""
    fin = time.monotonic() + CLES_MAX_S
    lues: dict[bytes, bytes | None] = {}

    def lire_une_fois(nom: bytes, *args: Any, **kwargs: Any) -> bytes | None:
        if nom not in lues:
            if time.monotonic() > fin:
                raise CouteTropCher
            lues[nom] = lire(nom, *args, **kwargs)
        return lues[nom]

    return lire_une_fois


def a_verifier(repondent: list[bool]) -> list[int]:
    """PURE. Les rangs à vérifier, dans l'ordre : ceux qui répondent de l'expéditeur, puis les
    autres, `SIGNATURES_MAX` au plus."""
    return sorted(range(len(repondent)), key=lambda i: not repondent[i])[:SIGNATURES_MAX]


def a_reprendre(brut: bytes) -> bool:
    """Ce message, dont une clé ne répond pas, se reprend-il à la relève suivante ?

    Oui pendant `REPRISE_MAX_S` depuis le premier report ; ensuite son verdict tombe, sans
    quoi il se vérifierait à chaque relève pour toujours. En mémoire : un redémarrage de
    l'API lui rend un délai entier, ce qui ne fait que l'attendre plus longtemps.
    """
    reports: dict[str, float] = contexte.etat("courriels_reportes")
    maintenant = time.monotonic()
    for ancien in [c for c, t in list(reports.items()) if maintenant - t > 2 * REPRISE_MAX_S]:
        reports.pop(ancien, None)
    premier = reports.setdefault(hashlib.sha256(brut).hexdigest(), maintenant)
    return maintenant - premier < REPRISE_MAX_S


def ou_renoncer(verifier: Callable[[], Any], brut: bytes) -> Any:
    """Le verdict de `verifier()` pour la relève : une vérification reportée se relance un
    jour durant, puis le message est refusé, avec son motif."""
    from app.utils.courriel_authenticite import Authenticite, VerificationReportee

    try:
        return verifier()
    except VerificationReportee:
        if a_reprendre(brut):
            raise
        return Authenticite(False, TROP_LONGUE)
