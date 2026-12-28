"""Deux gestes simultanés sur la même base : le second doit attendre la fin du premier.

`au_moment_de_valider` lance l'autre geste quand le premier a tout écrit et n'a pas encore validé :
c'est la fenêtre où une course se joue.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

import pytest

#: De quoi voir qu'un geste attend un verrou, sans ralentir la suite.
ATTENTE = 0.5


def attend(futur: Future) -> None:
    """Ce geste est retenu : il n'a pas rendu la main."""
    with pytest.raises(TimeoutError):
        futur.result(timeout=ATTENTE)


def au_moment_de_valider(monkeypatch, session, fil: ThreadPoolExecutor, autre: Callable) -> None:
    """Le prochain `commit` de `session` se joue pendant que `autre` tourne dans `fil`, et vérifie
    qu'il l'a attendu ; `autre` finit ensuite."""
    valider = session.commit

    def commit():
        session.flush()
        futur = fil.submit(autre)
        attend(futur)
        valider()
        futur.result(timeout=10)

    monkeypatch.setattr(session, "commit", commit)
