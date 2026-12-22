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

Le pool de la production (`database.ReserveBornee`) en tire sa règle : une requête
qui tient déjà une connexion n'en attend pas une seconde plus d'`ATTENTE_SECONDE`.
🔒 `tests/aides_connexions.py` relève, sur toute la suite, les secondes connexions
prises par une requête : une nouvelle est refusée, les connues se déclarent.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import event
from sqlalchemy.pool import Pool

#: L'attente d'une requête pour une SECONDE connexion d'un pool dont elle tient déjà
#: une (`database.ReserveBornee`) : au-delà, `ConnexionRefusee` — une réponse en
#: erreur, plutôt que retenir trente secondes la connexion que d'autres attendent.
#: `cache_relu` la reprend pour une valeur relue en base (#3897).
ATTENTE_SECONDE = 3.0

#: Le compte de la requête servie, par pool — un dictionnaire partagé par les fils
#: qui la servent ; `None` hors d'une requête (tâche planifiée, démarrage). Par pool :
#: une connexion au registre de la plateforme, ou le moteur sans pool de
#: `dialecte`, ne prend rien au pool de la copropriété.
_compte: ContextVar[dict[int, int] | None] = ContextVar("connexions_tenues", default=None)

#: La clé, dans `info` d'une connexion du pool, du compte qui l'a prise et de son pool.
_CLE = "compte_de_la_requete"


@contextmanager
def comptees() -> Iterator[None]:
    """Le bloc d'une requête : les connexions qu'elle prend y sont comptées."""
    jeton = _compte.set({})
    try:
        yield
    finally:
        _compte.reset(jeton)


def tenues(pool) -> int:
    """Les connexions de `pool` que tient la requête servie — 0 hors d'une requête."""
    compte = _compte.get()
    return compte.get(id(pool), 0) if compte else 0


def pool_de(mandataire):
    """Le pool d'une connexion prise (`_ConnectionFairy`, reçu à l'événement `checkout`).

    Attribut interne de SQLAlchemy : 🔒 `tests/test_secondes_connexions.py` tombe à la
    montée de version qui le déplacerait.
    """
    return mandataire._pool


def deja_comptee(fiche) -> bool:
    """Cette connexion du pool (`ConnectionRecord`) est-elle déjà au compte d'une requête ?"""
    return _CLE in fiche.info


@event.listens_for(Pool, "checkout")
def _prise(_connexion, fiche, mandataire) -> None:
    compte = _compte.get()
    if compte is not None:
        cle = id(pool_de(mandataire))
        compte[cle] = compte.get(cle, 0) + 1
        fiche.info[_CLE] = (compte, cle)


@event.listens_for(Pool, "checkin")
def _rendue(_connexion, fiche) -> None:
    porteur = fiche.info.pop(_CLE, None) if fiche is not None else None
    if porteur is not None:
        compte, cle = porteur
        compte[cle] -= 1
