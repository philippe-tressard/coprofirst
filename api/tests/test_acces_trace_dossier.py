"""Un geste sur un badge s'inscrit dans le dossier cité, sans son code ni ses portes (#4235).

Le code et les portes se lisent au registre des accès. Le porteur, lui, les reçoit dans sa cloche.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

import app.models.core  # noqa: F401 — relations entre modèles
from app.models.core import RoleUtilisateur, Ticket
from app.models.tickets import TicketEvolution
from tests.aides_badges import TYPES
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_suivi import affaire_ouverte


@pytest.mark.parametrize("type_acces", TYPES)
def test_le_dossier_dit_le_geste_et_rien_d_autre(moteur, type_acces):
    http, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
    affaire = affaire_ouverte(moteur, "Badge perdu")
    with Session(moteur) as s:
        numero = s.get(Ticket, affaire).numero
    corps = {"code": "SECRET-77", "porteur_id": ident, "ticket_numero": numero}
    cree = http.post(f"/acces/admin/{type_acces.cle}", json=corps)
    assert cree.status_code in (200, 201), cree.text
    corrige = http.patch(
        f"/acces/admin/{type_acces.cle}/{cree.json()['id']}",
        json={"commentaire": "vu", "ticket_numero": numero},
    )
    assert corrige.status_code == 200, corrige.text
    with Session(moteur) as s:
        fil = s.exec(select(TicketEvolution.contenu).where(TicketEvolution.ticket_id == affaire))
        assert list(fil) == [f"{type_acces.libelle} enregistré.", f"{type_acces.libelle} corrigé."]
    assert "SECRET-77" in http.get("/notifications").text
