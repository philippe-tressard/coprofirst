"""Les baux en cours — et, parmi eux, ceux qui attendent le départ du locataire précédent.

En cours : tout bail non terminé (#3972). Le conseil pose la question pour tous les lots à la
fois : la recherche des fiches, l'annuaire des personnes sans compte, les badges sous chaque bail.

## Le bail en ATTENTE (#4132)

Un arrivant se saisit avant le départ de celui qu'il remplace : deux baux courent alors sur le
même lot. Le second est en cours — il se lit, se corrige, se termine —, mais il ne donne encore
ni le lot ni un badge. Il attend :

- tant qu'un bail PLUS ANCIEN du lot court encore, sa sortie enregistrée ;
- puis, si l'ancien est parti plus tôt que prévu, jusqu'à sa propre date d'entrée.

Un bail posé sur un lot libre n'attend personne, même s'il commence plus tard : le bailleur y
remet ses badges quand il le veut, comme avant.

Tout ce qui demande « qui a ce lot aujourd'hui ? » lit `clause_en_place` ; le reste lit
`statut != termine`.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Optional

from sqlalchemy import Date, and_, cast, or_
from sqlalchemy.orm import aliased
from sqlmodel import Session, col, select

from app.models.bailleur import LocationBail, StatutBail
from app.utils import horloge


def clause_en_attente():
    """Ce bail en cours attend le départ du locataire qu'il remplace."""
    ancien = aliased(LocationBail)
    parti_plus_tot = and_(
        col(LocationBail.date_entree) > horloge.aujourd_hui(),
        #  Parti APRÈS la saisie de l'arrivant : c'est bien lui qu'on attendait.
        col(ancien.date_sortie_reelle) > cast(col(LocationBail.cree_le), Date),
        #  Terminé d'avance, c'est l'ancien geste (avant #4132) : l'arrivant a déjà tout reçu.
        col(ancien.date_sortie_reelle) <= horloge.aujourd_hui(),
    )
    remplace = (
        select(ancien.id)
        .where(
            ancien.lot_id == LocationBail.lot_id,
            col(ancien.id) < col(LocationBail.id),
            col(ancien.date_sortie_reelle).is_not(None),
            or_(col(ancien.statut) != StatutBail.termine, parti_plus_tot),
        )
        .correlate(LocationBail)
        .exists()
    )
    return and_(col(LocationBail.statut) != StatutBail.termine, remplace)


def clause_en_place():
    """Ce bail donne aujourd'hui son lot et ses badges : en cours, et n'attendant personne."""
    return and_(col(LocationBail.statut) != StatutBail.termine, ~clause_en_attente())


def en_attente(session: Session, bail: LocationBail) -> bool:
    return (
        session.exec(
            select(LocationBail.id).where(LocationBail.id == bail.id, clause_en_attente())
        ).first()
        is not None
    )


def libre_au(session: Session, lot_id: int, date_entree: Optional[date]) -> bool:
    """Un bail peut-il commencer ce jour-là sur ce lot — chacun de ses baux en cours en est-il
    parti avant, sa sortie enregistrée ? Le nouveau attendra ce départ."""
    sorties = session.exec(
        select(LocationBail.date_sortie_reelle).where(
            LocationBail.lot_id == lot_id, LocationBail.statut != StatutBail.termine
        )
    ).all()
    return all(s is not None and date_entree is not None and s <= date_entree for s in sorties)


def baux_en_cours(session: Session) -> Sequence[LocationBail]:
    return session.exec(select(LocationBail).where(LocationBail.statut != StatutBail.termine)).all()
