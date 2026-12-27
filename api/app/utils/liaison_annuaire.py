"""Lier un compte qui s'inscrit à sa fiche du conseil ou du syndic, par son nom.

Sorti d'`auto_match_service` le 26/12/2026 (#4128), qui touchait au plafond de modularité :
l'annuaire du conseil et du syndic n'a rien à voir avec les fichiers d'import que ce service
rapproche. Même règle, mêmes requêtes.
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.models.core import MembreCS, MembreSyndic
from app.utils.nom_valide import cle_de
from app.utils.rapprochement_noms import _cle_de_nom


def lier_a_l_annuaire(user, session: Session) -> dict:
    """Lie ce user aux membres CS et Syndic dont le NOM correspond (NFD, insensible casse).
    Ne committe pas — l'appelant doit faire session.commit()."""
    user_nom_norm = cle_de(user)[0]
    if not user_nom_norm:
        return {"cs": 0, "syndic": 0}

    cs_linked = 0
    for membre in session.exec(select(MembreCS)).all():
        if membre.user_id:
            continue
        if membre.nom and _cle_de_nom(membre.nom) == user_nom_norm:
            membre.user_id = user.id
            session.add(membre)
            cs_linked += 1

    syndic_linked = 0
    for membre in session.exec(select(MembreSyndic)).all():
        if membre.user_id:
            continue
        if membre.nom and _cle_de_nom(membre.nom) == user_nom_norm:
            membre.user_id = user.id
            session.add(membre)
            syndic_linked += 1

    return {"cs": cs_linked, "syndic": syndic_linked}
