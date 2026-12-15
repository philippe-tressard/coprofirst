"""Compter les requêtes SQL d'une lecture HTTP (#1838, #3431).

Une liste qui lit une table PAR ÉLÉMENT se voit au compte : le même pour 5 et pour 40
éléments, sinon une lecture se fait élément par élément. Écrit pour `/tickets` et
`/flux` (`test_requetes_listes_affaires`), servi aussi aux listes de la communauté
(`test_requetes_listes_communaute`).
"""

from __future__ import annotations

from collections import Counter
from contextlib import contextmanager

from sqlalchemy import event


@contextmanager
def compteur(moteur):
    """Les requêtes émises sur ce moteur pendant le bloc."""
    vues: list[str] = []

    def _noter(_conn, _curseur, instruction, *_args):
        vues.append(instruction)

    event.listen(moteur, "before_cursor_execute", _noter)
    try:
        yield vues
    finally:
        event.remove(moteur, "before_cursor_execute", _noter)


def repetees(vues: list[str]) -> str:
    """Les requêtes les plus répétées — celles qui se font élément par élément."""
    compte = Counter(" ".join(v.split())[:120] for v in vues)
    return "\n".join(f"  {n} × {sql}" for sql, n in compte.most_common(6))
