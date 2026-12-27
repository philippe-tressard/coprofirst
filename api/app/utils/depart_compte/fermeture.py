"""Fermer le compte d'une personne partie : l'état, la date et la trace, en un lieu (#4132)."""

from __future__ import annotations

from typing import Optional

from sqlmodel import Session

from app.models.core import Utilisateur
from app.models.departs import DepartCompte
from app.utils import horloge
from app.utils.fermeture_compte import desactiver
from app.utils.journal_securite import journaliser_securite


def fermer_apres_depart(
    session: Session, compte: Utilisateur, ligne: DepartCompte, acteur_id: Optional[int] = None
) -> None:
    """`acteur_id` : le membre du conseil ; vide, la tâche. Committe, puis journalise."""
    desactiver(session, compte)
    ligne.ferme_le = horloge.maintenant()
    session.add(ligne)
    session.commit()
    journaliser_securite(
        "compte_desactive",
        acteur_id=acteur_id,
        cible_id=compte.id,
        detail=f"départ du {ligne.depart_le.isoformat()}",
    )


__all__ = ["fermer_apres_depart"]
