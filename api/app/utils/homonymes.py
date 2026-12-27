"""Un nom porté par des personnes de foyers différents ne désigne personne : le conseil arbitre.

Règle de Philippe, 27/12/2026 : « s'il y a une homonymie dans la copropriété, il faut demander
l'arbitrage au CS ». Le nom ne suffit donc jamais à attribuer un lot ou une délégation quand un
autre foyer le porte. Des personnes du même nom qui ont un lot en commun forment un foyer : ce
n'est pas une homonymie. Ce qui est déjà attribué ne bouge pas.

Le nom d'un compte est celui que le conseil a validé (`utils/nom_valide`).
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
from app.utils.nom_valide import cle_de, nom_de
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
        if cle_de(c)[0] == cherche
        and (prenom is None or cle_de(c)[1] == cherche_prenom)
        and not est_compte_technique(c)
    ]


def _lots(session: Session, compte: Utilisateur) -> set[int]:
    return {lot.id for lot in lots_du_compte(session, compte.id)} if compte.id else set()


def d_un_autre_foyer(
    session: Session, compte: Utilisateur, nom: str, prenom: str
) -> list[Utilisateur]:
    """Qui, sans aucun lot en commun avec ce compte, porte ce nom ET ce prénom."""
    autres = porteurs_du_nom(session, nom, prenom, sauf=compte.id)
    siens = _lots(session, compte) if autres else set()
    return [autre for autre in autres if not siens & _lots(session, autre)]


def a_un_homonyme(session: Session, compte: Utilisateur) -> bool:
    """Quelqu'un d'un autre foyer porte-t-il son nom ET son prénom ?"""
    return bool(d_un_autre_foyer(session, compte, *nom_de(compte)))


def decrire(session: Session, compte: Utilisateur, langue: str) -> list[PorteurDuNom]:
    """Qui d'autre porte ce nom de famille, avec ses lots : ce que le conseil lit pour arbitrer."""
    nom, prenom = cle_de(compte)
    return [
        PorteurDuNom(
            nom_affiche=nom_affiche(c.prenom, c.nom),
            lots=[nom_du_lot(lot, langue=langue) for lot in lots_du_compte(session, c.id)],
            identique=cle_de(c)[1] == prenom,
        )
        for c in porteurs_du_nom(session, nom, sauf=compte.id)
    ]


__all__ = ["a_un_homonyme", "d_un_autre_foyer", "decrire", "porteurs_du_nom"]
