"""Le journal de sécurité et l'existence d'un compte, pour les tests de purge (#3440)."""

from __future__ import annotations

import logging

import pytest

from app.models.core import Utilisateur


@pytest.fixture()
def journal(caplog):
    """Les messages du journal de sécurité, relus à la demande."""
    caplog.set_level(logging.INFO, logger="securite")
    return lambda: [r.getMessage() for r in caplog.records if r.name == "securite"]


def existe(session, user_id: int) -> bool:
    """Le compte est-il encore en base ? (la session oublie ce qu'elle avait lu)."""
    session.expire_all()
    return session.get(Utilisateur, user_id) is not None
