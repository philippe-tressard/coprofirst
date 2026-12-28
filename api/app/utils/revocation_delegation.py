"""Révoquer une délégation — le geste, écrit une fois (#4129).

Deux portes : la route (le mandant, l'aidant ou le conseil), et la vente du dernier lot du
mandant, dont le proche n'a plus rien à lire ici.
"""

from __future__ import annotations

from datetime import datetime

from sqlmodel import Session

from app.models.delegations import Delegation, StatutDelegation
from app.utils.journal_securite import journaliser_securite
from app.utils.lots_delegues import eteindre
from app.utils.statuts_lus import invalider_cache as invalider_statuts_lus


def revoquer(session: Session, delegation: Delegation, acteur_id: int, le: datetime) -> None:
    """Ne committe pas."""
    delegation.statut = StatutDelegation.revoquee
    delegation.revoque_le = le
    delegation.revoque_par_id = acteur_id
    #  Le motif peut révéler une situation de santé : il ne sert plus (#3803).
    delegation.motif = ""
    session.add(delegation)
    eteindre(session)  # les lots qu'il tenait d'elle
    invalider_statuts_lus(delegation.aidant_id)  # l'héritage cesse avec elle (#1303)
    journaliser_securite(
        "delegation_revoquee",
        acteur_id=acteur_id,
        cible_id=delegation.mandant_id,
        detail=f"aidant={delegation.aidant_id}",
    )
