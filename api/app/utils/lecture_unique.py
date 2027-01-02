"""Lire toute la résidence une fois, et non pour chaque élément d'une liste (#4496).

Une règle qui juge UN compte relit, pour lui, tous les locataires ou tout le fichier des lots. Une
liste qui la pose à chaque compte en attente referait ces lectures autant de fois. Dans le bloc
`lecture_unique`, une lecture décorée par `lue_une_fois` se fait au premier appel, puis se garde.

⚠️ Seulement autour d'un calcul qui N'ÉCRIT RIEN : ce qui change pendant le bloc ne s'y voit pas. Ce
qu'une lecture gardée rend est partagé : on ne le modifie pas.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from typing import Any, TypeVar

from sqlmodel import Session

T = TypeVar("T")

#: Ce qui est déjà lu, par lecture et par session ; `None` hors d'un bloc : rien ne se garde.
_lu: ContextVar[dict[tuple[Callable, int], Any] | None] = ContextVar("lecture_unique", default=None)


@contextmanager
def lecture_unique() -> Iterator[None]:
    """Le temps d'un calcul en lecture seule."""
    jeton = _lu.set({})
    try:
        yield
    finally:
        _lu.reset(jeton)


def lue_une_fois(lire: Callable[[Session], T]) -> Callable[[Session], T]:
    """Décore une lecture qui ne dépend que de la session."""

    @wraps(lire)
    def lue(session: Session) -> T:
        lu = _lu.get()
        if lu is None:
            return lire(session)
        cle = (lire, id(session))
        if cle not in lu:
            lu[cle] = lire(session)
        return lu[cle]

    return lue


__all__ = ["lecture_unique", "lue_une_fois"]
