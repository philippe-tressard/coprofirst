"""⏸ Le stand-by d'une affaire : une pause, pas un état (#4298).

La coche se pose par une Suite, tout changement d'état la lève, les relances se taisent
jusqu'au jour de reprise, et un dossier clos ne s'y met pas.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi import BackgroundTasks, HTTPException
from pydantic import ValidationError
from sqlmodel import Session, select

from app.database import engine
from app.models.core import Ticket, TicketEvolution
from app.routers.tickets.evolutions import add_evolution
from app.schemas import TicketEvolutionCreate, TicketUpdate
from app.utils import horloge
from app.utils.nature_affaire import statut_pour
from app.utils.relance_syndic import conditions_relancable, conditions_suivies, ids_relancables
from app.utils.stand_by import reprise_en_cours
from tests.aides_fil import cs, nettoyer_affaires  # noqa: F401
from tests.aides_hasard import marque_unique


def _affaire(session: Session, auteur_id: int, statut: str = "en_cours") -> Ticket:
    t = Ticket(
        numero=f"TK-SB-{marque_unique()}",
        titre="Porte du local",
        description="Ne ferme plus",
        statut=statut,
        auteur_id=auteur_id,
    )
    session.add(t)
    session.commit()
    session.refresh(t)
    return t


def _suite(session, cs, ticket, **champs):
    champs.setdefault("type", "commentaire")
    champs.setdefault("notifier", False)
    add_evolution(ticket.id, TicketEvolutionCreate(**champs), BackgroundTasks(), session, cs)
    session.refresh(ticket)


def _pause(session, cs, ticket, **champs):
    reprise = horloge.aujourd_hui() + timedelta(days=15)
    _suite(
        session,
        cs,
        ticket,
        contenu="Devis attendu",
        stand_by=True,
        stand_by_reprise=reprise,
        **champs,
    )
    return reprise


def test_la_pause_garde_l_etat_et_tait_les_relances(cs):
    with Session(engine) as session:
        ticket = _affaire(session, cs.id)
        assert ids_relancables(session, {ticket.id}) == {ticket.id}
        reprise = _pause(session, cs, ticket)
        assert (ticket.statut, ticket.stand_by_reprise) == ("en_cours", reprise)
        assert ids_relancables(session, {ticket.id}) == set()
        #  Le jour de reprise venu, l'affaire revient au suivi sans qu'on la touche.
        ticket.stand_by_reprise = horloge.aujourd_hui()
        session.add(ticket)
        session.commit()
        assert ids_relancables(session, {ticket.id}) == {ticket.id}
        assert reprise_en_cours(ticket.stand_by_reprise) is None


@pytest.mark.parametrize("nouveau", ["chez_prestataire", "résolu"])
def test_un_changement_d_etat_leve_la_pause_et_le_fil_la_garde(cs, nouveau):
    with Session(engine) as session:
        ticket = _affaire(session, cs.id)
        _pause(session, cs, ticket)
        _suite(session, cs, ticket, type="etat", nouveau_statut=nouveau)
        assert ticket.stand_by_reprise is None
        fil = session.exec(select(TicketEvolution).where(TicketEvolution.ticket_id == ticket.id))
        assert any("En stand-by" in (e.contenu or "") for e in fil.all())


def test_recochee_dans_la_suite_qui_change_l_etat_la_pause_tient(cs):
    with Session(engine) as session:
        ticket = _affaire(session, cs.id)
        _pause(session, cs, ticket)
        reprise = _pause(session, cs, ticket, type="etat", nouveau_statut="chez_prestataire")
        assert (ticket.statut, ticket.stand_by_reprise) == ("chez_prestataire", reprise)


def test_decocher_leve_la_pause(cs):
    with Session(engine) as session:
        ticket = _affaire(session, cs.id)
        _pause(session, cs, ticket)
        _suite(session, cs, ticket, contenu="On reprend", stand_by=False)
        assert ticket.stand_by_reprise is None


@pytest.mark.parametrize(
    "statut, champs",
    [
        ("résolu", {}),
        ("en_cours", {"stand_by_reprise": None}),
        ("en_cours", {"contenu": " "}),
        ("en_cours", {"type": "etat", "nouveau_statut": "annulé"}),
    ],
)
def test_refus(cs, statut, champs):
    with Session(engine) as session:
        ticket = _affaire(session, cs.id, statut)
        corps = {
            "contenu": "Attente",
            "stand_by": True,
            "stand_by_reprise": horloge.aujourd_hui() + timedelta(days=3),
            **champs,
        }
        with pytest.raises(HTTPException) as refus:
            _suite(session, cs, ticket, **corps)
        assert refus.value.status_code == 422


def test_a_confirmer_est_prepare_mais_pas_ouvert():
    with pytest.raises(ValidationError):
        TicketUpdate(statut="a_confirmer")
    #  La création prend une chaîne libre : sa liste blanche est `statut_pour`.
    assert statut_pour("panne", "a_confirmer", est_cs=True) == "ouvert"


def test_le_crayon_leve_la_pause_et_le_suivi_la_garde(cs):
    with Session(engine) as session:
        ticket = _affaire(session, cs.id)
        _pause(session, cs, ticket)
        assert len(conditions_relancable()) == len(conditions_suivies()) + 1
        suivies = select(Ticket.id).where(Ticket.id == ticket.id, *conditions_suivies())
        assert session.exec(suivies).all() == [ticket.id]
        ticket.statut = "en_ag"  # l'écriture directe : correction, fusion, lot
        session.add(ticket)
        session.commit()
        session.refresh(ticket)
        assert ticket.stand_by_reprise is None
