"""Un compte vient d'être rattaché à un lot comme copropriétaire : ce qui l'y attendait le rejoint.

- le bail en cours que personne ne tenait (`bailleur_du_lot.adopter_baux_sans_bailleur`, #3778) ;
- la demande de badge saisie à son nom quand il n'avait pas de compte
  (`demandes_acces.demandeurs.rejoindre_le_proprietaire`, #4404).

Deux balayages, rejouables sans effet. Chaque geste qui rattache un copropriétaire appelle `suivre`,
une fois ses liens écrits : la validation d'un compte et la résolution des imports
(`resolution_lots`), le lot que le conseil confirme (`lignes_proposees`), la ligne d'import qu'il
corrige ou résout. Une vente rend elle-même ses baux : elle n'appelle que le second.
"""

from __future__ import annotations

from sqlmodel import Session

from app.utils.bailleur_du_lot import adopter_baux_sans_bailleur
from app.utils.demandes_acces.demandeurs import rejoindre_le_proprietaire


def suivre(session: Session) -> int:
    """Rend le nombre de baux repris. Ne committe pas."""
    session.flush()
    rejoindre_le_proprietaire(session)
    return adopter_baux_sans_bailleur(session)


__all__ = ["suivre"]
