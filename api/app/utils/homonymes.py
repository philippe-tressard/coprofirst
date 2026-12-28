"""Un nom porté par des personnes de foyers différents ne désigne personne : le conseil arbitre.

Règle de Philippe, 27/12/2026 : « s'il y a une homonymie dans la copropriété, il faut demander
l'arbitrage au CS ». Le nom ne suffit donc jamais à attribuer un lot ou une délégation quand un
autre foyer le porte. Des personnes du même nom qui ont un lot en commun forment un foyer : ce
n'est pas une homonymie. Ce qui est déjà attribué ne bouge pas.

La question « ce nom est-il ambigu ? » se pose ici, et nulle part ailleurs. 🔒 `test_homonymes.py`.
"""

from __future__ import annotations

from typing import Optional

from sqlmodel import Session

from app.models.core import Utilisateur
from app.schemas_arrivee import PorteurDuNom
from app.utils.comptes import comptes_ouverts, est_compte_technique
from app.utils.libelles_lot import nom_du_lot
from app.utils.lots_rattaches import lots_du_compte
from app.utils.noms import nom_affiche
from app.utils.rapprochement_noms import _cle_de_nom


def porteurs_du_nom(
    session: Session, nom: Optional[str], prenom: Optional[str] = None, *, sauf: int | None = None
) -> list[Utilisateur]:
    """Les comptes ouverts qui portent ce nom de famille — et ce prénom, s'il est donné."""
    cherche, cherche_prenom = _cle_de_nom(nom), _cle_de_nom(prenom)
    if not cherche:
        return []
    return [
        c
        for c in comptes_ouverts(session, sauf=sauf)
        if _cle_de_nom(c.nom) == cherche
        and (prenom is None or _cle_de_nom(c.prenom) == cherche_prenom)
        and not est_compte_technique(c)
    ]


def _lots(session: Session, compte: Utilisateur) -> set[int]:
    return {lot.id for lot in lots_du_compte(session, compte.id)} if compte.id else set()


def a_un_homonyme(session: Session, compte: Utilisateur) -> bool:
    """Quelqu'un d'un autre foyer porte-t-il son nom ET son prénom ?"""
    autres = porteurs_du_nom(session, compte.nom, compte.prenom or "", sauf=compte.id)
    siens = _lots(session, compte) if autres else set()
    return any(not siens & _lots(session, autre) for autre in autres)


def decrire(session: Session, compte: Utilisateur, langue: str) -> list[PorteurDuNom]:
    """Qui d'autre porte ce nom de famille, avec ses lots : ce que le conseil lit pour arbitrer."""
    prenom = _cle_de_nom(compte.prenom)
    return [
        PorteurDuNom(
            nom_affiche=nom_affiche(c.prenom, c.nom),
            lots=[nom_du_lot(lot, langue=langue) for lot in lots_du_compte(session, c.id)],
            identique=_cle_de_nom(c.prenom) == prenom,
        )
        for c in porteurs_du_nom(session, compte.nom, sauf=compte.id)
    ]


__all__ = ["a_un_homonyme", "decrire", "porteurs_du_nom"]
