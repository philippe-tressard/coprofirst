"""Tous les baux en cours de la copropriété — la requête, écrite une fois (#3972).

Le conseil la pose pour tous les lots à la fois : la recherche des fiches, l'annuaire des
personnes sans compte, les badges sous chaque bail. En cours : tout bail non terminé.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlmodel import Session, select

from app.models.bailleur import LocationBail, StatutBail


def baux_en_cours(session: Session) -> Sequence[LocationBail]:
    return session.exec(select(LocationBail).where(LocationBail.statut != StatutBail.termine)).all()
