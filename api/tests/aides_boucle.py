"""Relever les instructions SQL jouées SUR la boucle d'événements (#3481).

L'API sert d'un seul processus : une instruction exécutée dans le fil de la boucle fige
toutes les requêtes le temps de son aller-retour avec PostgreSQL. `run_in_threadpool`
l'exécute dans un fil du pool, où aucune boucle ne tourne — c'est ce que l'écouteur
distingue : `asyncio.get_running_loop()` ne réussit que dans le fil de la boucle.
"""

from __future__ import annotations

import asyncio
from contextlib import contextmanager

from sqlalchemy import event
from sqlalchemy.engine import Engine


@contextmanager
def sql_sur_la_boucle(moteur=Engine):
    """Les instructions émises DANS le fil de la boucle, pendant le bloc — sur ce moteur,
    ou sur tous (`Engine`, le défaut : le registre a le sien)."""
    vues: list[str] = []

    def _noter(_conn, _curseur, instruction, *_args):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return  # un fil du pool, ou du code synchrone : hors de la boucle
        vues.append(" ".join(instruction.split())[:120])

    event.listen(moteur, "before_cursor_execute", _noter)
    try:
        yield vues
    finally:
        event.remove(moteur, "before_cursor_execute", _noter)


def exiger_aucune(vues: list[str]) -> None:
    """Le relevé de `sql_sur_la_boucle` est vide — sinon, les instructions vues."""
    assert not vues, f"{len(vues)} instruction(s) SQL sur la boucle :\n" + "\n".join(vues)


def jouer_hors_boucle(coroutine):
    """Joue la coroutine sur une boucle neuve, et rend son résultat ; échoue si elle a
    émis une instruction SQL dans le fil de la boucle."""
    with sql_sur_la_boucle() as vues:
        rendu = asyncio.run(coroutine)
    exiger_aucune(vues)
    return rendu
