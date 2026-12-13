"""Retirer d'un coup les appareils d'un compte : téléphones, montres, TV (#3435).

Écrit trois fois avant #3435 (`push/appareils`, `jetons_montre`, `jetons_tv`), au nom
du modèle près. La journalisation reste à l'appelant, qui sait POURQUOI il retire :
reprise du compte (`jetons_rafraichissement.revoquer_tout`), désactivation
(`admin/utilisateurs`).
"""

from __future__ import annotations

from typing import Any

from sqlmodel import Session, delete


def retirer_du_compte(session: Session, modele: Any, utilisateur_id: int) -> int:
    """Retire toutes les lignes de `modele` (qui porte `utilisateur_id`) de ce compte, et
    rend leur nombre. Ne valide pas la transaction."""
    resultat = session.exec(delete(modele).where(modele.utilisateur_id == utilisateur_id))
    return resultat.rowcount or 0


__all__ = ["retirer_du_compte"]
