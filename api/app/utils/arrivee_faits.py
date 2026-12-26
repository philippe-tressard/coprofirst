"""Les baux et les ventes déjà enregistrés au nom d'un compte (#4130).

Ce sont eux qui règlent une arrivée déclarée : `arrivee_declaree` les lit quand la réponse arrive
APRÈS eux, et quand l'un d'eux est défait — il en reste peut-être un autre qui la règle encore.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import date
from typing import NamedTuple, Optional

from sqlmodel import Session, col, select

from app.models.bailleur import StatutBail
from app.models.core import LocationBail, StatutUtilisateur, Utilisateur
from app.models.ventes import RoleVente, Vente, VenteLot, VentePartie


class Fait(NamedTuple):
    lot_id: int
    le: Optional[date]


def faits_du_compte(
    session: Session, compte: Utilisateur, *, sauf_baux: Collection[int] = ()
) -> list[Fait]:
    """D'un locataire, ses baux en cours ; d'un autre, ses achats non annulés."""
    if compte.statut == StatutUtilisateur.locataire:
        baux = session.exec(
            select(LocationBail).where(
                LocationBail.locataire_id == compte.id, LocationBail.statut != StatutBail.termine
            )
        ).all()
        return [Fait(b.lot_id, b.date_entree) for b in baux if b.id not in sauf_baux]
    achats = session.exec(
        select(VenteLot.lot_id, Vente.date_vente)
        .join(Vente, col(Vente.id) == VenteLot.vente_id)
        .join(VentePartie, col(VentePartie.vente_id) == Vente.id)
        .where(
            VentePartie.compte_id == compte.id,
            VentePartie.role == RoleVente.acheteur.value,
            col(Vente.annulee_le).is_(None),
        )
    ).all()
    return [Fait(lot_id, le) for lot_id, le in achats]


__all__ = ["Fait", "faits_du_compte"]
