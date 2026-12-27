"""Qui est rattaché à la copropriété, qui en est parti, et quand son compte se ferme (#4132)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta
from typing import Optional

from sqlmodel import Session, col, func, or_, select

from app.auth.deps import est_moderateur
from app.auth.operateur import est_operateur
from app.models.bailleur import LocationBail, StatutBail
from app.models.core import Mandat, StatutUtilisateur, UserLot, Utilisateur
from app.models.delegations import Delegation, StatutDelegation
from app.models.departs import DepartCompte
from app.models.gouvernance import MembreCS, MembreSyndic
from app.models.ventes import RoleVente, Vente, VentePartie
from app.utils import horloge
from app.utils.comptes import comptes_ouverts

#: Le délai annoncé, compté du départ ou du message. Philippe, 26/12/2026.
DELAI_FERMETURE_JOURS = 30

#: Les messages d'un passage : les fermetures s'échelonnent de même.
MESSAGES_PAR_PASSAGE = 3
#: Au-delà, le passage ne ferme AUCUN compte et prévient : horloge faussée, base restaurée ?
FERMETURES_MAX = 10

_FONCTIONS = (StatutUtilisateur.syndic, StatutUtilisateur.admin_technique)


def _du_jour(fin):
    return or_(fin.is_(None), fin >= horloge.aujourd_hui())


def rattaches(session: Session) -> set[int]:
    """Les comptes que quelque chose rattache encore : lot, bail en cours, mandat, délégation, ou
    fonction au conseil, à l'administration ou au syndic."""
    mandat = (col(Mandat.actif).is_(True), _du_jour(col(Mandat.date_fin)))
    #  À venir ou sans réponse, une délégation rattache déjà ; finie, plus.
    delegation = (
        col(Delegation.statut).in_([StatutDelegation.active, StatutDelegation.en_attente]),
        _du_jour(col(Delegation.date_fin)),
    )
    #  En attente compris : l'arrivant d'un bail à venir a un lien.
    bail = (LocationBail.statut != StatutBail.termine,)
    ids: set[int | None] = set()
    for colonne, conditions in (
        (UserLot.user_id, (col(UserLot.actif).is_(True),)),
        (LocationBail.locataire_id, bail),
        (LocationBail.bailleur_id, bail),
        (Mandat.mandataire_id, mandat),
        (Mandat.bailleur_id, mandat),
        (Delegation.aidant_id, delegation),
        (Delegation.mandant_id, delegation),
        (MembreCS.user_id, ()),
        (MembreSyndic.user_id, ()),
    ):
        ids.update(session.exec(select(colonne).where(*conditions)).all())
    ids |= {
        compte.id
        for compte in session.exec(select(Utilisateur)).all()
        if compte.statut in _FONCTIONS or est_moderateur(compte) or est_operateur(compte)
    }
    return {i for i in ids if i is not None}


def comptes_sans_lien(session: Session) -> dict[int, Utilisateur]:
    """Les comptes ouverts que rien ne rattache, partis ou non."""
    lies = rattaches(session)
    return {c.id: c for c in comptes_ouverts(session) if c.id not in lies}


def departs(session: Session) -> dict[int, date]:
    """Le dernier départ enregistré de chaque compte : la fin d'un de ses baux, ou une de ses
    ventes. Sans date, un bail terminé n'est pas un départ : on ne sait pas quand il a eu lieu."""
    jours: dict[int, date] = {}
    baux = select(LocationBail.locataire_id, func.max(LocationBail.date_sortie_reelle)).where(
        LocationBail.statut == StatutBail.termine,
        col(LocationBail.locataire_id).is_not(None),
        col(LocationBail.date_sortie_reelle).is_not(None),
    )
    ventes = (
        select(VentePartie.compte_id, func.max(Vente.date_vente))
        .join(Vente, col(Vente.id) == col(VentePartie.vente_id))
        .where(
            VentePartie.role == RoleVente.vendeur.value,
            col(VentePartie.compte_id).is_not(None),
            col(Vente.annulee_le).is_(None),
        )
    )
    for requete, cle in ((baux, LocationBail.locataire_id), (ventes, VentePartie.compte_id)):
        for compte_id, jour in session.exec(requete.group_by(cle)).all():
            jours[compte_id] = max(jour, jours.get(compte_id, jour))
    return jours


def ferme_le_jour(depart_le: date, prevenu: date) -> date:
    """PURE. Trente jours après la plus tardive des deux dates."""
    return max(depart_le, prevenu) + timedelta(days=DELAI_FERMETURE_JOURS)


def echeance(ligne: DepartCompte) -> Optional[date]:
    """Le jour où ce compte se ferme d'office — `None` : jamais, en l'état."""
    if ligne.prevenu_le is None or ligne.garde_le is not None:
        return None
    return ferme_le_jour(ligne.depart_le, horloge.jour_civil(ligne.prevenu_le))


def lignes_de(session: Session, comptes: Iterable[int]) -> dict[int, DepartCompte]:
    lignes = select(DepartCompte).where(col(DepartCompte.utilisateur_id).in_(list(comptes)))
    return {ligne.utilisateur_id: ligne for ligne in session.exec(lignes).all()}


__all__ = [
    "DELAI_FERMETURE_JOURS",
    "FERMETURES_MAX",
    "MESSAGES_PAR_PASSAGE",
    "comptes_sans_lien",
    "departs",
    "echeance",
    "ferme_le_jour",
    "lignes_de",
    "rattaches",
]
