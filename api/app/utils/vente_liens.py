"""Qui est copropriétaire d'un lot, et qui n'y est rattaché que POUR lui (#4129).

L'accès d'un gestionnaire ou d'un aidant s'écrit de deux façons : un lien de type `mandataire`, ou
la COPIE du lien de la personne qu'il aide, posée à la validation de son compte
(`routers/admin/comptes`) — son type dit alors « propriétaire » ou « bailleur ». Le lire comme un
copropriétaire en ferait un vendeur ; l'oublier lui laisserait lire les badges de l'acheteur.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from sqlmodel import Session, col, or_, select

from app.models.core import Mandat, StatutUtilisateur, TypeLien, UserLot, Utilisateur
from app.models.delegations import Delegation
from app.utils.rapprochement_noms import _cle_de_nom

COPROPRIETAIRES = (TypeLien.propriétaire, TypeLien.bailleur)

#: Les profils qui n'ont un lot que pour la personne qu'ils aident.
_POUR_AUTRUI = (StatutUtilisateur.mandataire, StatutUtilisateur.aidant)

#: À joindre à `UserLot` et `Utilisateur` : un lien actif de copropriétaire, tenu pour soi.
EST_COPROPRIETAIRE = (
    col(UserLot.actif).is_(True),
    col(UserLot.type_lien).in_(COPROPRIETAIRES),
    col(Utilisateur.statut).not_in(_POUR_AUTRUI),
)


def liens_coproprietaires(session: Session, *conditions) -> Sequence[UserLot]:
    return session.exec(
        select(UserLot)
        .join(Utilisateur, col(Utilisateur.id) == UserLot.user_id)
        .where(*EST_COPROPRIETAIRE, *conditions)
    ).all()


def _aide(compte: Utilisateur, vendeurs: Iterable[Utilisateur]) -> bool:
    """La personne que ce compte a dit aider, à son inscription, est l'un des vendeurs."""
    dite = (_cle_de_nom(compte.nom_aide), _cle_de_nom(compte.prenom_aide))
    return all(dite) and dite in {(_cle_de_nom(v.nom), _cle_de_nom(v.prenom)) for v in vendeurs}


def liens_pour_autrui(
    session: Session, lot_ids: list[int], vendeurs: list[Utilisateur]
) -> list[UserLot]:
    """Les liens que la vente éteint avec ceux des vendeurs.

    Plus aucun copropriétaire inscrit sur le lot : tous. S'il en reste un — la vente d'une part —,
    seulement ceux que leur mandat, leur délégation ou leur inscription relie à un vendeur.
    """
    ids = {v.id for v in vendeurs}
    restes = {
        lien.lot_id
        for lien in liens_coproprietaires(session, col(UserLot.lot_id).in_(lot_ids))
        if lien.user_id not in ids
    }
    mandats = set(
        session.exec(
            select(Mandat.mandataire_id, Mandat.lot_id).where(col(Mandat.bailleur_id).in_(ids))
        ).all()
    )
    delegues = set(
        session.exec(select(Delegation.aidant_id).where(col(Delegation.mandant_id).in_(ids))).all()
    )
    lignes = session.exec(
        select(UserLot, Utilisateur)
        .join(Utilisateur, col(Utilisateur.id) == UserLot.user_id)
        .where(
            col(UserLot.lot_id).in_(lot_ids),
            col(UserLot.actif).is_(True),
            or_(
                UserLot.type_lien == TypeLien.mandataire,
                col(UserLot.type_lien).in_(COPROPRIETAIRES)
                & col(Utilisateur.statut).in_(_POUR_AUTRUI),
            ),
        )
        .order_by(col(UserLot.id))
    ).all()
    return [
        lien
        for lien, compte in lignes
        if lien.lot_id not in restes
        or (compte.id, lien.lot_id) in mandats
        or compte.id in delegues
        or _aide(compte, vendeurs)
    ]


__all__ = ["COPROPRIETAIRES", "EST_COPROPRIETAIRE", "liens_coproprietaires", "liens_pour_autrui"]
