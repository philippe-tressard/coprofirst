"""Ce qui ne se défait pas attend que la transaction soit VALIDÉE — écrit une fois.

Un geste hors de la base — avertir un téléphone (`push/porte`), effacer un fichier
(`fichiers_sans_porteur`, #3805 #3832) — ne se reprend pas si la transaction qui l'a décidé
est annulée ensuite. Il se RETIENT donc dans la session SQLAlchemy (`session.info`),
et part au `commit` seulement ; un `rollback` l'oublie.

`retenir` rend le contenant où l'appelant ajoute ce qu'il retient (un ensemble, un
dictionnaire…) : plusieurs gestes d'une même transaction s'y cumulent, et l'action
part UNE fois, avec le tout.
"""

from __future__ import annotations

from typing import Callable, TypeVar

from sqlalchemy import event
from sqlmodel import Session

C = TypeVar("C")

#: Dans `session.info` : {nom du contenant: action à lancer à la validation}.
_ACTIONS = "apres_validation"


def retenir(
    session: Session, nom: str, fabrique: Callable[[], C], action: Callable[[C], None]
) -> C:
    """Le contenant `nom` de la session, créé par `fabrique` ; `action(contenant)`
    partira après le prochain `commit`, s'il n'est pas vide — jamais après un `rollback`."""
    contenant = session.info.setdefault(nom, fabrique())
    session.info.setdefault(_ACTIONS, {})[nom] = action
    if not event.contains(session, "after_commit", _apres_commit):
        event.listen(session, "after_commit", _apres_commit)
        event.listen(session, "after_rollback", _apres_rollback)
    return contenant


def _apres_rollback(session: Session) -> None:
    for nom in session.info.pop(_ACTIONS, {}):
        session.info.pop(nom, None)


def _apres_commit(session: Session) -> None:
    for nom, action in session.info.pop(_ACTIONS, {}).items():
        contenant = session.info.pop(nom, None)
        if contenant:
            action(contenant)
