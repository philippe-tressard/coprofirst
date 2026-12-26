"""Qui est copropriétaire d'un lot, et qui n'y est rattaché que POUR lui (#4129).

L'accès d'un gestionnaire ou d'un aidant s'écrit de deux façons : un lien de type `mandataire`, ou
la COPIE du lien de la personne qu'il aide, posée à la validation de son compte
(`routers/admin/comptes`) — son type dit alors « propriétaire » ou « bailleur ». Un fils peut aussi
aider sa mère ET posséder une part : rien, dans les données, ne distingue ce lien d'une copie.

La vente éteint l'accès de qui gérait ou aidait pour le vendeur : la politique de confidentialité
le dit. Quand le site ne sait pas pour qui, il ne devine pas, il demande au conseil — et rien ne
s'enregistre sans réponse.

| Le lien | Un copropriétaire reste | Plus aucun |
|---|---|---|
| `mandataire`, relié au vendeur seul | s'éteint | s'éteint |
| `mandataire`, relié à qui reste seul | demeure | — |
| `mandataire`, relié aux deux ou à personne | question | s'éteint |
| copie présumée, reliée à qui reste seul | demeure | — |
| copie présumée, sinon | question | question |

« Relié » : un mandat actif sur ce lot, une délégation active, ou la personne qu'il a dit aider en
s'inscrivant.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Optional

from sqlmodel import Session, col, select

from app.models.core import Mandat, StatutUtilisateur, TypeLien, UserLot, Utilisateur
from app.models.delegations import Delegation, StatutDelegation
from app.utils.rapprochement_noms import _cle_de_nom

COPROPRIETAIRES = (TypeLien.propriétaire, TypeLien.bailleur)

#: Les profils dont le lien peut n'être que la copie de celui d'un autre.
_POUR_AUTRUI = (StatutUtilisateur.mandataire, StatutUtilisateur.aidant)

Ligne = tuple[UserLot, Utilisateur]


@dataclass
class AccesTiers:
    """L'accès au lot de quelqu'un qui n'est ni vendeur, ni acheteur."""

    lien: UserLot
    compte: Utilisateur
    #: Le conseil doit dire pour qui.
    demande: bool = False
    #: Il s'éteint avec la vente ; `None` : la réponse manque.
    fin: Optional[bool] = None


def liens_ouverts(session: Session, types: Iterable[TypeLien], *conditions) -> Sequence[Ligne]:
    return session.exec(
        select(UserLot, Utilisateur)
        .join(Utilisateur, col(Utilisateur.id) == UserLot.user_id)
        .where(col(UserLot.actif).is_(True), col(UserLot.type_lien).in_(list(types)), *conditions)
        .order_by(col(UserLot.id))
    ).all()


def copies_presumees(lignes: Iterable[Ligne]) -> set[int]:
    """Les liens de copropriétaire qui n'en sont peut-être pas un : ceux d'un aidant ou d'un
    gestionnaire, sur un lot qui a un autre copropriétaire. Seul sur le lot, il en est le
    propriétaire. `lignes` : TOUS les liens de copropriétaire de ces lots."""
    lignes = list(lignes)
    pour_soi = {lien.lot_id for lien, compte in lignes if compte.statut not in _POUR_AUTRUI}
    return {
        lien.id
        for lien, compte in lignes
        if compte.statut in _POUR_AUTRUI and lien.lot_id in pour_soi
    }


class _Relations:
    """Pour qui un compte gère ou aide, d'après ce que le site sait."""

    def __init__(self, session: Session, lot_ids: list[int]):
        self.mandats = set(
            session.exec(
                select(Mandat.mandataire_id, Mandat.lot_id, Mandat.bailleur_id).where(
                    col(Mandat.lot_id).in_(lot_ids), col(Mandat.actif).is_(True)
                )
            ).all()
        )
        self.delegations = set(
            session.exec(
                select(Delegation.aidant_id, Delegation.mandant_id).where(
                    Delegation.statut == StatutDelegation.active
                )
            ).all()
        )

    def relie(self, compte: Utilisateur, lot_id: int, personnes: Iterable[Utilisateur]) -> bool:
        dite = (_cle_de_nom(compte.nom_aide), _cle_de_nom(compte.prenom_aide))
        return any(
            (compte.id, lot_id, p.id) in self.mandats
            or (compte.id, p.id) in self.delegations
            or (all(dite) and dite == (_cle_de_nom(p.nom), _cle_de_nom(p.prenom)))
            for p in personnes
            if p.id != compte.id
        )


def classer(
    session: Session,
    lot_ids: list[int],
    vendeurs: list[Utilisateur],
    acheteurs: set[int],
    reponses: dict[int, bool],
) -> tuple[set[int], list[AccesTiers]]:
    """Les lots où un copropriétaire reste, et l'accès de chaque tiers.

    `reponses` : `{lien: s'éteint-il ?}`. L'acheteur qui gérait déjà le lot n'est pas un tiers : il
    en devient copropriétaire par ce même lien.
    """
    ids, relations = {v.id for v in vendeurs}, _Relations(session, lot_ids)
    sur_ces_lots = col(UserLot.lot_id).in_(lot_ids)
    siens = liens_ouverts(session, COPROPRIETAIRES, sur_ces_lots)
    copies = copies_presumees(siens)
    restants: dict[int, list[Utilisateur]] = {i: [] for i in lot_ids}
    for lien, compte in siens:
        if lien.id not in copies and compte.id not in ids:
            restants[lien.lot_id].append(compte)

    tiers = []
    gestionnaires = liens_ouverts(session, [TypeLien.mandataire], sur_ces_lots)
    for lien, compte in [ligne for ligne in siens if ligne[0].id in copies] + list(gestionnaires):
        if compte.id in ids | acheteurs:
            continue
        copie, reste = lien.id in copies, restants[lien.lot_id]
        du_vendeur = relations.relie(compte, lien.lot_id, vendeurs)
        du_restant = relations.relie(compte, lien.lot_id, reste)
        acces = AccesTiers(lien, compte)
        if du_restant and not du_vendeur:
            acces.fin = False
        elif not copie and (not reste or (du_vendeur and not du_restant)):
            acces.fin = True
        else:
            acces.demande, acces.fin = True, reponses.get(lien.id)
        if copie and acces.fin is False:
            #  Il garde un lien de copropriétaire : le lot en a encore un.
            reste.append(compte)
        tiers.append(acces)
    return {lot_id for lot_id, comptes in restants.items() if comptes}, tiers


__all__ = [
    "AccesTiers",
    "COPROPRIETAIRES",
    "classer",
    "copies_presumees",
    "liens_ouverts",
]
