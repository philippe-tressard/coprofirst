"""Des doubles en mémoire d'une session et des tâches de fond (#3441).

`_Session` était recopiée dans deux fichiers, `_Tampon` aussi (sous le nom
`_TachesDeFond` dans le second).
"""

from __future__ import annotations


class SessionUnModele:
    """Une session qui rend LE modèle, et note ce qui a été enregistré."""

    def __init__(self, modele):
        self._modele = modele
        self.commits = 0

    def get(self, _classe, _id):
        return self._modele

    def add(self, _objet):
        pass

    def commit(self):
        self.commits += 1

    def refresh(self, _objet):
        pass


class TamponTaches:
    """Une `BackgroundTasks` de test — elle retient au lieu d'exécuter."""

    def __init__(self):
        self.taches = []

    def add_task(self, fonction, *args, **kwargs):
        self.taches.append((fonction, args, kwargs))
