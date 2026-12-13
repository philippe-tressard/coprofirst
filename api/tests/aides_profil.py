"""Modifier son profil comme `PATCH /auth/me`, la route appelée en direct (#3462).

Le même `_modifier` était recopié dans trois fichiers (décor des fêtes, saisie d'une
affaire, langue).
"""

from __future__ import annotations

from fastapi import BackgroundTasks

from app.routers.auth_profil import MeUpdate, update_me
from tests.conftest import requete_de_test


def modifier_mon_profil(session, user, **champs):
    """`update_me` avec `champs`, pour `user`, dans `session`."""
    return update_me(
        requete_de_test("/auth/me", "PATCH"),
        MeUpdate(**champs),
        BackgroundTasks(),
        session=session,
        user=user,
    )
