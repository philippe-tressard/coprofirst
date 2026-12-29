"""Ce qu'un compte dépose dans une journée (`limiter.LIMITE_FICHIERS_PAR_COMPTE`).

Appelé par la seule porte d'écriture (`fichiers.enregistrer_fichier_recu`), AVANT l'écriture :
un dépôt refusé ne laisse rien sur le disque. Ne retire ni n'examine aucun fichier déjà là.
"""

from __future__ import annotations

from math import ceil

from fastapi import HTTPException

from app.utils import tours
from app.utils.limiter import (
    LIMITE_FICHIERS_PAR_COMPTE,
    LIMITE_MEGAOCTETS_PAR_COMPTE,
    compter_par_compte,
)

TROP_DE_FICHIERS = "Vous avez envoyé trop de fichiers aujourd'hui : réessayez demain."


def compter_un_depot(user, octets: int) -> None:
    """Compte le fichier au compte de `user` — 429 au-delà. Une pièce jointe relevée d'un
    courriel, une tâche de fond : rien ne se compte, et rien ne s'y perd."""
    compte_id = getattr(user, "id", None)
    if compte_id is None or not tours.pour_un_visiteur():
        return
    megaoctets = max(1, ceil(octets / 1_000_000))
    if not (
        compter_par_compte(LIMITE_FICHIERS_PAR_COMPTE, "fichiers", compte_id)
        and compter_par_compte(LIMITE_MEGAOCTETS_PAR_COMPTE, "megaoctets", compte_id, megaoctets)
    ):
        raise HTTPException(429, TROP_DE_FICHIERS)
