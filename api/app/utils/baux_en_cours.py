"""Les baux en cours — et, parmi eux, ceux qui attendent le départ du locataire précédent.

En cours : tout bail non terminé (#3972). Le conseil pose la question pour tous les lots à la
fois : la recherche des fiches, l'annuaire des personnes sans compte, les badges sous chaque bail.

## Le bail en ATTENTE (#4132)

Un arrivant se saisit avant le départ de celui qu'il remplace : deux baux courent alors sur le
même lot. Le second est en cours — il se lit, se corrige, se termine —, mais il ne donne encore
ni le lot ni un badge : il attend sa date d'entrée. L'ancien garde tout jusqu'à sa sortie, ce jour
COMPRIS ; s'ils tombent le même jour, les deux se croisent et ont le lot ensemble.

Un bail posé sur un lot libre n'attend personne, même s'il commence plus tard : le bailleur y
remet ses badges quand il le veut, comme avant.

Tout ce qui demande « qui a ce lot aujourd'hui ? » lit `clause_en_place` ; le reste lit
`statut != termine`.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import Date, and_, cast, or_
from sqlalchemy.orm import aliased
from sqlmodel import Session, col, select

from app.models.bailleur import LocationBail, StatutBail
from app.utils import horloge
from app.utils.dates_fr import date_courte


def _suit_un_depart():
    """Ce bail en cours a été saisi à la suite d'un locataire dont la sortie est écrite."""
    ancien = aliased(LocationBail)
    parti_depuis = and_(
        #  Parti APRÈS la saisie de l'arrivant : c'est bien lui qu'on attendait.
        col(ancien.mis_a_jour_le) > col(LocationBail.cree_le),
        col(ancien.date_sortie_reelle) >= cast(col(LocationBail.cree_le), Date),
        #  Terminé d'avance, c'est l'ancien geste (avant #4132) : l'arrivant a déjà tout reçu.
        col(ancien.date_sortie_reelle) <= horloge.aujourd_hui(),
    )
    remplace = (
        select(ancien.id)
        .where(
            ancien.lot_id == LocationBail.lot_id,
            col(ancien.id) < col(LocationBail.id),
            col(ancien.date_sortie_reelle).is_not(None),
            or_(col(ancien.statut) != StatutBail.termine, parti_depuis),
        )
        .correlate(LocationBail)
        .exists()
    )
    return and_(
        col(LocationBail.statut) != StatutBail.termine,
        #  Sans date d'entrée, le locataire est là — dit à part : une comparaison à NULL rendrait
        #  NULL, et `clause_en_place` l'écarterait en silence.
        col(LocationBail.date_entree).is_not(None),
        remplace,
    )


def clause_en_attente():
    """Ce bail en cours attend d'entrer, à la suite d'un locataire dont la sortie est écrite."""
    return and_(_suit_un_depart(), col(LocationBail.date_entree) > horloge.aujourd_hui())


def entres_apres_attente(session: Session) -> Sequence[LocationBail]:
    """Les baux qui suivent un départ, et dont le locataire entre — aujourd'hui, ou hier si le
    passage a manqué. Pas au-delà : le conseil peut retirer ce lot à la main, et le garde."""
    return session.exec(
        select(LocationBail).where(
            _suit_un_depart(),
            col(LocationBail.date_entree) <= horloge.aujourd_hui(),
            col(LocationBail.date_entree) >= horloge.aujourd_hui() - timedelta(days=1),
        )
    ).all()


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


def ids_en_attente(session: Session) -> set[int]:
    """Tous les baux qui attendent d'entrer, d'une requête — pour une liste."""
    return set(session.exec(select(LocationBail.id).where(clause_en_attente())).all())


def suivants(session: Session, bail: LocationBail) -> Sequence[LocationBail]:
    """Les baux en cours saisis à la suite de celui-ci, dont la sortie est écrite — entrés ou
    non, le plus ancien d'abord. Sans sortie écrite, deux baux d'un lot ne se suivent pas."""
    if bail.date_sortie_reelle is None:
        return []
    return session.exec(
        select(LocationBail)
        .where(
            LocationBail.lot_id == bail.lot_id,
            col(LocationBail.id) > bail.id,
            LocationBail.statut != StatutBail.termine,
            col(LocationBail.date_entree) >= bail.date_sortie_reelle,
        )
        .order_by(col(LocationBail.id))
    ).all()


def exiger_apres_le_depart(
    session: Session, bail: LocationBail, date_entree: Optional[date]
) -> None:
    """L'arrivée d'un bail en attente ne se place pas avant le départ de l'ancien, et ne
    s'efface pas : sans date, il serait entré — 409."""
    if not en_attente(session, bail):
        return
    depart = session.exec(
        select(LocationBail.date_sortie_reelle).where(
            LocationBail.lot_id == bail.lot_id,
            col(LocationBail.id) < bail.id,
            LocationBail.statut != StatutBail.termine,
            col(LocationBail.date_sortie_reelle) > (date_entree or date.min),
        )
    ).first()
    if depart:
        jour = date_courte(depart)
        raise HTTPException(
            409, f"Le locataire précédent part le {jour} : l'arrivée ne peut pas être avant"
        )


def libre_au(session: Session, lot_id: int, date_entree: Optional[date]) -> bool:
    """Un bail peut-il commencer ce jour-là sur ce lot — chacun de ses baux en cours en est-il
    parti ce jour-là au plus tard, sa sortie enregistrée ? Le nouveau attendra son entrée."""
    sorties = session.exec(
        select(LocationBail.date_sortie_reelle).where(
            LocationBail.lot_id == lot_id, LocationBail.statut != StatutBail.termine
        )
    ).all()
    return all(s is not None and date_entree is not None and s <= date_entree for s in sorties)


def baux_en_cours(session: Session) -> Sequence[LocationBail]:
    return session.exec(select(LocationBail).where(LocationBail.statut != StatutBail.termine)).all()
