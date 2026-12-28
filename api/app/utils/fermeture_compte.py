"""Désactiver un compte — par l'administration, par le conseil ou par la tâche (#4132).

Le geste s'écrivait dans la route d'Admin › Utilisateurs seule. L'état est celui que la purge
connaît (`comptes.DESACTIVATION`) : sa date fait courir les deux ans avant la suppression.
"""

from __future__ import annotations

from sqlmodel import Session

from app.auth.jetons_rafraichissement import revoquer_sessions
from app.models.core import Utilisateur
from app.utils.comptes import DESACTIVATION, marquer_decide


def desactiver(session: Session, compte: Utilisateur) -> None:
    """Il ne se connecte plus, et rien de ce qu'il avait ouvert ne revit s'il est rouvert :
    sessions, montres, TV, téléphones (`revoquer_sessions`). Sans `commit` ni
    trace : l'appelant sait qui agit, et journalise `compte_desactive` une fois enregistré."""
    compte.actif = False
    marquer_decide(compte, DESACTIVATION)
    revoquer_sessions(session, compte.id)
    session.add(compte)


__all__ = ["desactiver"]
