"""Des doubles en mémoire d'une session, des tâches de fond et de l'envoi SMTP (#3441).

`_Session` était recopiée dans deux fichiers, `_Tampon` aussi (sous le nom
`_TachesDeFond` dans le second). `faux_smtp` est une FIXTURE : un fichier de tests
l'importe par son nom (#3481).
"""

from __future__ import annotations

import pytest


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


@pytest.fixture
def faux_smtp(monkeypatch):
    """L'envoi réel remplacé : ce qui part est noté, rien ne sort."""
    partis: list = []

    class _FauxFastMail:
        def __init__(self, cfg):
            pass

        async def send_message(self, message):
            partis.append(message)

    monkeypatch.setattr("fastapi_mail.FastMail", _FauxFastMail)
    #  La connexion n'est pas ce qu'on éprouve : sa validation exigerait un serveur réel.
    monkeypatch.setattr("app.utils.email.connexion_smtp", lambda *a, **k: None)
    return partis
