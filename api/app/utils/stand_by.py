"""⏸ Le stand-by d'une affaire : une pause, pas un état (#4298).

L'affaire garde son état, donc qui a la main ; les relances se taisent jusqu'au jour de
reprise. Tout changement d'état la lève, quel que soit l'écrivain (une Suite, une
correction, une fusion) : la porte est l'attribut `Ticket.statut` lui-même.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import event, or_
from sqlmodel import col

from app.auth.deps import exiger_moderateur
from app.models.tickets import Ticket
from app.utils import horloge
from app.utils.dates_fr import date_longue
from app.utils.etat_affaire import affaire_close
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.nature_affaire import est_actualite
from app.utils.valeurs import valeur


@event.listens_for(Ticket.statut, "set", active_history=True)
def _lever_au_changement_d_etat(ticket: Ticket, nouveau, ancien, _initiateur) -> None:
    if ticket.stand_by_reprise is not None and str(valeur(nouveau)) != str(valeur(ancien)):
        ticket.stand_by_reprise = None


def reprise_en_cours(reprise: Optional[date]) -> Optional[date]:
    """Le jour de reprise tant qu'il est à venir, sinon `None` — la pause est finie."""
    return reprise if reprise and reprise > horloge.aujourd_hui() else None


def condition_hors_stand_by():
    """La condition SQL « pas en pause » — le pendant de `reprise_en_cours`."""
    return or_(
        col(Ticket.stand_by_reprise).is_(None),
        col(Ticket.stand_by_reprise) <= horloge.aujourd_hui(),
    )


def appliquer(ticket: Ticket, body: Any, user: Any) -> Optional[str]:
    """Pose ou lève la pause demandée par une Suite ; rend la ligne à tracer au fil.

    `body.stand_by` absent : la Suite n'en dit rien. Se joue APRÈS le changement d'état
    de la même Suite, pour que la coche posée avec lui tienne.
    """
    demande = body.stand_by
    if demande is None:
        return None
    exiger_moderateur(user, "Seul le conseil syndical met un dossier en stand-by")
    if not demande:
        if ticket.stand_by_reprise is None:
            return None
        ticket.stand_by_reprise = None
        return "Fin du stand-by"
    if est_actualite(ticket) or affaire_close(ticket.statut):
        raise HTTPException(422, "Un dossier clos ou une actualité ne se met pas en stand-by")
    if reprise_en_cours(body.stand_by_reprise) is None:
        raise HTTPException(422, "Le stand-by demande une date de reprise à venir")
    if not (body.contenu or "").strip():
        raise HTTPException(422, "Le stand-by demande un commentaire")
    ticket.stand_by_reprise = body.stand_by_reprise
    return f"En stand-by jusqu'au {date_longue(body.stand_by_reprise, LANGUE_PAR_DEFAUT)}"


__all__ = ["appliquer", "condition_hors_stand_by", "reprise_en_cours"]
