"""Annuler une vente : rendre ce qu'elle a changé, ou dire pourquoi ce n'est plus possible (#4129).

Une erreur de saisie se répare tant que personne n'a rien fait depuis. Passé un geste de plus —
un bail terminé, un badge remis, une seconde vente —, rendre l'état d'avant effacerait ce geste :
l'annulation se refuse, avec son motif, et le conseil corrige à la main.

`motif_de_refus` sert à la fiche du lot (le bouton) et au geste (`annuler`) : une seule règle.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from app.models.acces import Telecommande, Vigik
from app.models.bailleur import GesteBail, LocationBail, NatureGeste, RemiseObjet, StatutBail
from app.models.core import Mandat, StatutUtilisateur, TypeLien, UserLot, Utilisateur
from app.models.delegations import Delegation, StatutDelegation
from app.models.validations import CommandeAcces, StatutCommande
from app.models.ventes import NatureEffet, RoleVente, Vente, VenteEffet, VenteLot, VentePartie
from app.utils import horloge
from app.utils.arrivee_declaree import lot_a_refaire
from app.utils.historique_bail import tracer
from app.utils.journal_securite import journaliser_securite
from app.utils.lots_delegues import eteindre
from app.utils.mes_batiments import invalider_cache
from app.utils.resolution_acces import changer_de_main
from app.utils.roles_du_statut import changer_statut, rendre_roles
from app.utils.statuts_lus import invalider_cache as invalider_statuts_lus
from app.utils.types_acces import TYPES_ACCES
from app.utils.valeurs import valeur
from app.utils.ventes import INACTIF, parties_de

DEJA = "Cette vente est déjà annulée."
ANCIENNE = "Cette vente est trop ancienne : ce qu'elle avait changé n'est plus gardé."
REVENDU = "Un de ces lots a été revendu depuis."
DISPARU = "Un élément que la vente avait changé a été supprimé depuis."
MOTIFS: dict[NatureEffet, str] = {
    #  Le vendeur, mais aussi son agence ou son aidant : la vente les détache ensemble.
    NatureEffet.lien_vendeur: (
        "Une personne que la vente avait détachée d'un de ces lots y a été rattachée de nouveau."
    ),
    NatureEffet.lien_acheteur: "Un acheteur n'est plus rattaché à un de ces lots.",
    NatureEffet.bail: "Un bail de ces lots a changé depuis la vente.",
    NatureEffet.objet: "Un objet remis au locataire a changé depuis la vente.",
    NatureEffet.badge: "Un badge a été remis à quelqu'un depuis la vente.",
    NatureEffet.mandat: "Un mandat de gestion a changé depuis la vente.",
    NatureEffet.delegation: "La délégation d'un vendeur a changé depuis la vente.",
    NatureEffet.commande: "Une demande de badge a été reprise depuis la vente.",
    NatureEffet.compte: "Le profil d'un vendeur ou d'un acheteur a changé depuis la vente.",
}
NOUVEAU_BAIL = "Un bail a été enregistré sur un de ces lots depuis la vente."

#: Nature → la colonne de sa cible, et son modèle. Un badge en a deux.
_CIBLES: dict[NatureEffet, tuple[tuple[str, type], ...]] = {
    NatureEffet.lien_vendeur: (("lien_id", UserLot),),
    NatureEffet.lien_acheteur: (("lien_id", UserLot),),
    NatureEffet.bail: (("bail_id", LocationBail),),
    NatureEffet.objet: (("objet_id", RemiseObjet),),
    NatureEffet.badge: (("vigik_id", Vigik), ("telecommande_id", Telecommande)),
    NatureEffet.mandat: (("mandat_id", Mandat),),
    NatureEffet.delegation: (("delegation_id", Delegation),),
    NatureEffet.commande: (("commande_id", CommandeAcces),),
    NatureEffet.compte: (("compte_id", Utilisateur),),
}


def _cible(session: Session, effet: VenteEffet) -> Any:
    for colonne, modele in _CIBLES[NatureEffet(effet.nature)]:
        identifiant = getattr(effet, colonne)
        if identifiant is not None:
            return session.get(modele, identifiant)
    return None


def _effets(session: Session, vente_id: int) -> Sequence[VenteEffet]:
    return session.exec(
        select(VenteEffet).where(VenteEffet.vente_id == vente_id).order_by(col(VenteEffet.id))
    ).all()


#: Ce que la vente et les inscriptions écrivent d'elles-mêmes sur un bail, et ce qui se dit de ses
#: locataires sans rien y changer (#4323) : ce n'est pas un geste fait depuis.
_GESTES_NEUTRES = (
    NatureGeste.vendu,
    NatureGeste.bailleur_inscrit,
    NatureGeste.bailleur_retire,
    NatureGeste.locataire_inscrit,
    NatureGeste.meme_foyer,
)


def _bail_retouche(session: Session, bail_id: int, vente: Vente) -> bool:
    return (
        session.exec(
            select(GesteBail.id).where(
                GesteBail.bail_id == bail_id,
                col(GesteBail.le) > vente.enregistree_le,
                col(GesteBail.geste).not_in([g.value for g in _GESTES_NEUTRES]),
            )
        ).first()
        is not None
    )


def _comme_la_vente_l_a_laisse(
    session: Session, vente: Vente, effet: VenteEffet, cible: Any, acheteurs: set[int]
) -> bool:
    """Personne n'a touché à cette chose depuis."""
    nature = NatureEffet(effet.nature)
    if nature == NatureEffet.lien_vendeur:
        reste = effet.apres == TypeLien.locataire.value and effet.avant != effet.apres
        return cible.actif == reste and valeur(cible.type_lien) == effet.apres
    if nature == NatureEffet.lien_acheteur:
        return cible.actif and valeur(cible.type_lien) == effet.apres
    if nature == NatureEffet.bail:
        #  Sans bailleur, ou repris par un acheteur inscrit depuis.
        repris = cible.bailleur_id is None or cible.bailleur_id in acheteurs
        intact = cible.statut != StatutBail.termine and not cible.notes
        return repris and intact and not _bail_retouche(session, cible.id, vente)
    if nature == NatureEffet.objet:
        return not cible.notes
    if nature == NatureEffet.badge:
        intact = cible.user_id is None and cible.modifie_le == vente.enregistree_le
        #  Corriger une ligne d'import ne date pas de geste : la place du badge le dit (#4169).
        en_place = not cible.chez_locataire and cible.lot_id in _lots(session, vente.id)
        return intact and en_place
    if nature == NatureEffet.mandat:
        return not cible.actif
    if nature == NatureEffet.commande:
        return cible.statut == StatutCommande.refusee
    if nature == NatureEffet.delegation:
        return cible.statut == StatutDelegation.revoquee
    return valeur(cible.statut) == effet.apres


def _lots(session: Session, vente_id: int) -> list[int]:
    return list(session.exec(select(VenteLot.lot_id).where(VenteLot.vente_id == vente_id)).all())


def _acheteurs(session: Session, vente_id: int) -> set[int]:
    return {
        i
        for i in session.exec(
            select(VentePartie.compte_id).where(
                VentePartie.vente_id == vente_id, VentePartie.role == RoleVente.acheteur.value
            )
        ).all()
        if i is not None
    }


def motif_de_refus(session: Session, vente: Vente) -> Optional[str]:
    """Pourquoi cette vente ne s'annule plus, ou `None`."""
    if vente.annulee_le is not None:
        return DEJA
    if not parties_de(session, vente.id):
        return ANCIENNE
    lots = _lots(session, vente.id)
    if session.exec(
        select(Vente.id)
        .join(VenteLot, col(VenteLot.vente_id) == Vente.id)
        .where(
            col(VenteLot.lot_id).in_(lots),
            col(Vente.id) > vente.id,
            col(Vente.annulee_le).is_(None),
        )
    ).first():
        return REVENDU
    if session.exec(
        select(LocationBail.id).where(
            col(LocationBail.lot_id).in_(lots), col(LocationBail.cree_le) > vente.enregistree_le
        )
    ).first():
        return NOUVEAU_BAIL
    acheteurs = _acheteurs(session, vente.id)
    effets = _effets(session, vente.id)
    #  Le gestionnaire du vendeur, reconnu depuis comme l'acheteur : le même lien a changé deux
    #  fois, seul le dernier état se juge.
    repris = {e.lien_id for e in effets if e.nature == NatureEffet.lien_acheteur.value}
    for effet in effets:
        cible = _cible(session, effet)
        if cible is None:
            if effet.nature == NatureEffet.commande.value:
                continue  # effacée avec le nom qu'elle portait (`conservation`) : rien à rendre
            return DISPARU
        if effet.nature == NatureEffet.lien_vendeur.value and effet.lien_id in repris:
            continue
        if not _comme_la_vente_l_a_laisse(session, vente, effet, cible, acheteurs):
            return MOTIFS[NatureEffet(effet.nature)]
    return None


def _rendre_le_lien(session: Session, effet: VenteEffet, lien: UserLot) -> None:
    if effet.avant is None:
        session.delete(lien)  # la vente l'avait créé
    else:
        type_lien, _, inactif = effet.avant.partition(INACTIF[0])
        lien.type_lien, lien.actif = TypeLien(type_lien), not inactif
        if effet.delegation_id is not None:
            lien.delegation_id = effet.delegation_id
        session.add(lien)
    invalider_cache(effet.compte_id)


def _rendre_le_compte(
    session: Session, effet: VenteEffet, cible: Any, acteur: Utilisateur, le
) -> None:
    nature = NatureEffet(effet.nature)
    if nature in (NatureEffet.lien_vendeur, NatureEffet.lien_acheteur):
        _rendre_le_lien(session, effet, cible)
        return
    if nature == NatureEffet.bail:
        cible.bailleur_id, cible.notes = effet.compte_id, effet.note
        tracer(session, cible, NatureGeste.vente_annulee, acteur.id, le=le)
    elif nature == NatureEffet.objet:
        cible.notes = effet.note
    elif nature == NatureEffet.badge:
        cle = "vigik" if effet.vigik_id else "telecommande"
        changer_de_main(session, TYPES_ACCES[cle], cible, effet.compte_id, acteur)
    elif nature == NatureEffet.mandat:
        cible.actif, cible.date_fin = True, effet.date_avant
    elif nature == NatureEffet.commande:
        cible.statut = StatutCommande.en_attente
        cible.motif_refus = cible.traite_par_id = cible.traite_le = None
    elif nature == NatureEffet.delegation:
        cible.statut = StatutDelegation(effet.avant)
        cible.revoque_le = cible.revoque_par_id = None  # son motif, effacé, ne revient pas
        invalider_statuts_lus(cible.aidant_id)
    else:
        changer_statut(cible, StatutUtilisateur(effet.avant), acteur_id=acteur.id)
        rendre_roles(cible, (effet.roles_avant or "").split(","))
    session.add(cible)


def annuler(session: Session, vente: Vente, acteur: Utilisateur) -> None:
    """Rend au lot et aux personnes ce que la vente avait changé. Ne committe pas.

    Le nom d'un acheteur sans compte, les notes gardées et la liste des effets s'effacent : la
    vente n'a pas eu lieu. Restent ses lots, sa date et ses comptes, jusqu'à la purge.
    """
    if motif_de_refus(session, vente):
        raise HTTPException(409, "Cette vente ne s'annule plus : la fiche du lot dit pourquoi")
    le = horloge.maintenant()
    effets = _effets(session, vente.id)
    vente.annulee_le, vente.annulee_par_id = le, acteur.id
    session.add(vente)
    #  Du dernier au premier : l'acheteur perd son lien avant que son profil ne redevienne.
    for effet in reversed(effets):
        cible = _cible(session, effet)
        session.delete(effet)
        session.flush()
        if cible is not None:
            _rendre_le_compte(session, effet, cible, acteur, le)
    #  Ce qu'un acheteur a déclaré de cet achat redevient à traiter (#4130).
    for compte_id in _acheteurs(session, vente.id):
        for lot_id in _lots(session, vente.id):
            lot_a_refaire(session, compte_id, lot_id, vente.date_vente)
    for partie in parties_de(session, vente.id):
        partie.nom = partie.prenom = None
        session.add(partie)
    journaliser_securite("vente_annulee", acteur_id=acteur.id, detail=f"vente {vente.id}")
    eteindre(session)  # l'aidant de l'acheteur tenait ce lot de lui
    session.flush()


def oublier_les_notes(session: Session) -> int:
    """Les notes du vendeur ne sont gardées que pour l'annulation : dès qu'elle est refusée, elles
    s'effacent. Rend le nombre de notes effacées. Ne committe pas."""
    gardees: dict[int, list[VenteEffet]] = {}
    for effet in session.exec(select(VenteEffet).where(col(VenteEffet.note).is_not(None))).all():
        gardees.setdefault(effet.vente_id, []).append(effet)
    effacees = 0
    for vente_id, effets in gardees.items():
        vente = session.get(Vente, vente_id)
        if vente is None or motif_de_refus(session, vente) is None:
            continue
        for effet in effets:
            effet.note = None
            session.add(effet)
        effacees += len(effets)
    return effacees


__all__ = ["annuler", "motif_de_refus", "oublier_les_notes"]
