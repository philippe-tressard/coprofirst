"""Les connexions à la base que tient la requête servie (#3899).

Le pool tient quinze connexions (`database.creer_moteur`), et une page en demande
jusqu'à dix-sept à la fois. Une requête qui en tient une et en demande une SECONDE
— une session neuve ouverte pendant que celle de la route est encore prise
(`contexte.nouvelle_session`) — ne rend rien tant qu'elle ne l'a pas reçue : si les
quinze teneurs en sont là, plus rien n'avance pendant le délai du pool, `/health`
compris (#3897).

Ce module compte, pour chaque requête, les connexions qu'elle tient — par la
connexion, jamais par le fil : la dépendance `get_session`, la route et la fermeture
de la session ne tournent pas toujours dans le même fil du pool. Le compte se pose à
l'entrée de la requête (`contexte.ResolutionCopropriete`) dans une variable de
contexte, que `run_in_threadpool` recopie dans le fil qui sert ; chaque connexion
prise retient le compte qui l'a prise, et le décrémente à son retour au pool, dans
quelque fil que ce soit.

🔒 `tests/aides_connexions.py` relève, sur toute la suite, les secondes connexions
prises par une requête : une nouvelle est refusée, les connues se déclarent.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import event
from sqlalchemy.pool import Pool

#: Le compte de la requête servie — une liste d'un entier, partagée par les fils qui
#: la servent ; `None` hors d'une requête (tâche planifiée, démarrage).
_compte: ContextVar[list[int] | None] = ContextVar("connexions_tenues", default=None)

#: La clé, dans `info` d'une connexion du pool, du compte qui l'a prise.
_CLE = "compte_de_la_requete"


@contextmanager
def comptees() -> Iterator[None]:
    """Le bloc d'une requête : les connexions qu'elle prend y sont comptées."""
    jeton = _compte.set([0])
    try:
        yield
    finally:
        _compte.reset(jeton)


def tenues() -> int:
    """Les connexions que tient la requête servie — 0 hors d'une requête."""
    compte = _compte.get()
    return compte[0] if compte else 0


def deja_comptee(fiche) -> bool:
    """Cette connexion du pool (`ConnectionRecord`) est-elle déjà au compte d'une requête ?"""
    return _CLE in fiche.info


@event.listens_for(Pool, "checkout")
def _prise(_connexion, fiche, _mandataire) -> None:
    compte = _compte.get()
    if compte is not None:
        compte[0] += 1
        fiche.info[_CLE] = compte


@event.listens_for(Pool, "checkin")
def _rendue(_connexion, fiche) -> None:
    compte = fiche.info.pop(_CLE, None) if fiche is not None else None
    if compte is not None:
        compte[0] -= 1
