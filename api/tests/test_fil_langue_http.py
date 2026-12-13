"""Le fil d'activité sert ses phrases dans la langue du lecteur, par HTTP (#3392).

Le pendant de `test_fil_langue.py`, qui lit le dépôt sans base : ce fichier exige la base
(une affaire au fil), et se tient à part pour que le balayage du dépôt reste sans base.
"""

from __future__ import annotations

import pytest

from app.models.core import RoleUtilisateur
from tests.aides_http import base_http, client_http
from tests.aides_suivi import affaire_ouverte


@pytest.fixture()
def moteur():
    with base_http() as m:
        yield m


def test_le_fil_sert_ses_phrases_en_anglais(moteur):
    """La carte d'une affaire neuve dit « New case » ; en français, rien ne change."""
    ident = affaire_ouverte(moteur, "Ascenseur", statut="ouvert")
    details = {}
    for langue in ("fr", "en"):
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
        fil = http.get("/flux").json()
        cartes = fil["items"] if isinstance(fil, dict) else fil
        (carte,) = [c for c in cartes if (c.get("meta") or {}).get("ticket_id") == ident]
        details[langue] = carte["detail"]
    assert details == {"fr": "Nouveau ticket", "en": "New case"}
