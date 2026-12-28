"""Un nom porté par des personnes de foyers différents ne désigne personne : le conseil arbitre.

Règle de Philippe, 27/12/2026 : « s'il y a une homonymie dans la copropriété, il faut demander
l'arbitrage au CS ». Le nom ne suffit donc jamais à attribuer un lot, un badge ou une délégation
quand un autre foyer le porte. Des personnes du même nom qui ont un lot en commun forment un
foyer : ce n'est pas une homonymie. Ce qui est déjà attribué ne bouge pas.

Le nom d'un compte est celui que le conseil a validé (`utils/nom_valide`).
La question « ce nom est-il ambigu ? » se pose ici, et nulle part ailleurs. 🔒 `test_homonymes.py`.
"""

from __future__ import annotations

from typing import Optional

from sqlmodel import Session

from app.models.core import TypeLien, Utilisateur
from app.schemas_arrivee import PorteurDuNom
from app.utils.comptes import comptes_ouverts, est_compte_technique
from app.utils.libelles_lot import nom_du_lot
from app.utils.lots_rattaches import est_au_lot, liens_actifs_de, lots_du_compte
from app.utils.nom_valide import cle_de, cles_de, nom_de
from app.utils.noms import nom_affiche
from app.utils.rapprochement_noms import _cle_de_nom, nomme_la_personne

#: Les liens de qui possède le lot, ou le gère pour lui.
_TITRES = (TypeLien.propriétaire, TypeLien.bailleur, TypeLien.mandataire)


def comptes_nommables(
    session: Session, *, sauf: int | None = None
) -> list[tuple[Utilisateur, set[str]]]:
    """Les comptes qu'un nom peut désigner — ouverts, et d'une personne —, avec leurs clés de
    rapprochement. Un compte fermé, en attente ou technique ne compte jamais pour un foyer."""
    return [
        (c, cles_de(c)) for c in comptes_ouverts(session, sauf=sauf) if not est_compte_technique(c)
    ]


def porteurs_du_nom(
    session: Session, nom: Optional[str], prenom: Optional[str] = None, *, sauf: int | None = None
) -> list[Utilisateur]:
    """Les comptes ouverts qui portent ce nom de famille — et ce prénom, s'il est donné."""
    cherche, cherche_prenom = _cle_de_nom(nom), _cle_de_nom(prenom)
    if not cherche:
        return []
    return [
        c
        for c, _ in comptes_nommables(session, sauf=sauf)
        if cle_de(c)[0] == cherche and (prenom is None or cle_de(c)[1] == cherche_prenom)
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


def _un_seul_foyer(session: Session, comptes: list[Utilisateur]) -> bool:
    """Ces comptes se rejoignent-ils tous par un lot en commun, de proche en proche ?"""
    restes = [_lots(session, c) for c in comptes]
    foyer = restes.pop() if restes else set()
    while restes:
        lies = [lots for lots in restes if lots & foyer]
        if not lies:
            return False
        restes = [lots for lots in restes if not lots & foyer]
        foyer = foyer.union(*lies)
    return True


def foyer_nomme(
    session: Session,
    cellule: str,
    candidats: list[Utilisateur],
    *,
    proprietaire: bool = True,
    lot_id: int | None = None,
) -> list[Utilisateur]:
    """Parmi les comptes que le nom d'une ligne de badge peut désigner, ceux du SEUL foyer qu'elle
    désigne — aucun si deux foyers le portent.

    Un foyer partage ses accès (règle du 03/08/2026) : seul avec son nom, il est désigné, quel que
    soit le prénom du fichier. Deux foyers : le lot de la ligne les départage, sinon le nom entier,
    sinon le conseil.
    """
    retenus = list(candidats)
    if len(retenus) > 1 and proprietaire:
        a_un_titre = [
            c
            for c in retenus
            if any(lien.type_lien in _TITRES for lien in liens_actifs_de(session, c.id))
        ]
        retenus = a_un_titre or retenus
    if len(retenus) > 1 and lot_id:
        retenus = [c for c in retenus if est_au_lot(session, c.id, lot_id)] or retenus
    if len(retenus) > 1:
        retenus = [c for c in retenus if nomme_la_personne(cellule, *nom_de(c))] or retenus
    return retenus if len(retenus) < 2 or _un_seul_foyer(session, retenus) else []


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


__all__ = [
    "a_un_homonyme",
    "comptes_nommables",
    "d_un_autre_foyer",
    "decrire",
    "foyer_nomme",
    "porteurs_du_nom",
]
