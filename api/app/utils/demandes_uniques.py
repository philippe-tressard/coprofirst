"""Un traitement long demandé deux fois n'est lancé qu'une fois.

Une sauvegarde ou un export demandé à la main part en tâche de fond : rien à l'écran
n'empêche de cliquer encore. La seconde demande reçoit alors la réponse de la première —
même code, même corps —, et aucun second traitement ne part.

L'état vit en mémoire, par copropriété (`contexte.etat`) : l'API est un seul processus
(`utils/tours`), et un redémarrage emporte la tâche de fond avec lui.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from app import contexte

#: Une demande dont la tâche n'a pas commencé dans ce délai est perdue (la connexion s'est
#: coupée avant la fin de la réponse, et la tâche de fond n'est pas partie) : la suivante la
#: remplace. Une tâche de fond démarre dans la seconde.
DEMARRAGE_MAX_S = 60.0

_verrou = threading.Lock()


@dataclass
class _Demande:
    reponse: Any
    demandee: float
    commencee: bool = False


def _demandes() -> dict[str, _Demande]:
    return contexte.etat("demandes_uniques")


def une_seule_fois(traitement: str, lancer: Callable[[], Any]) -> Any:
    """La réponse de la demande en cours pour ce traitement, sinon celle de `lancer()`."""
    with _verrou:
        en_cours = _demandes().get(traitement)
        if en_cours is not None and (
            en_cours.commencee or time.monotonic() - en_cours.demandee < DEMARRAGE_MAX_S
        ):
            return en_cours.reponse
        reponse = lancer()
        _demandes()[traitement] = _Demande(reponse, time.monotonic())
        return reponse


@contextmanager
def en_traitement(traitement: str) -> Iterator[None]:
    """Le bloc de la tâche de fond : à sa fin, une nouvelle demande relance le traitement."""
    with _verrou:
        demande = _demandes().get(traitement)
        if demande is not None:
            demande.commencee = True
    try:
        yield
    finally:
        with _verrou:
            if _demandes().get(traitement) is demande:
                _demandes().pop(traitement, None)
