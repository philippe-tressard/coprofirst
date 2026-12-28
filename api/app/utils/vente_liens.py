"""Qui est copropriétaire d'un lot, et qui n'y est rattaché que POUR lui (#4129).

L'accès d'un gestionnaire ou d'un aidant s'écrit de deux façons : un lien de type `mandataire`, ou
la COPIE du lien de la personne qu'il aide, posée à la validation de son compte
(`routers/admin/comptes`) — son type dit alors « propriétaire » ou « bailleur ». Un fils peut aussi
aider sa mère ET posséder une part : rien, dans les données, ne distingue ce lien d'une copie.

Ce que le site sait : `UserLot.delegation_id` marque la copie posée depuis le 27/12/2026
(`utils/lots_delegues`), quel que soit le profil du compte. Il ne dit rien des liens d'avant.

La vente éteint l'accès de qui gérait ou aidait pour le vendeur : la politique de confidentialité
le dit. Quand le site ne sait pas pour qui, il ne devine pas, il demande au conseil — et rien ne
s'enregistre sans réponse.

| Le lien | Un copropriétaire reste | Plus aucun |
|---|---|---|
| `mandataire`, relié au vendeur seul | s'éteint | s'éteint |
| `mandataire`, relié à qui reste seul | demeure | — |
| `mandataire`, relié aux deux ou à personne | question | s'éteint |
| copropriétaire au profil d'aidant ou de gestionnaire, relié à qui reste seul | demeure | — |
| le même, sinon | question | question |

« Relié » : un mandat actif sur ce lot, une délégation active, ou la personne qu'il a dit aider en
s'inscrivant. L'aidant d'un vendeur resté locataire SUIT : son lien devient celui d'un locataire.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Optional

from sqlmodel import Session, col, select

from app.models.core import Mandat, StatutUtilisateur, TypeLien, UserLot, Utilisateur
from app.models.delegations import Delegation, StatutDelegation
from app.utils.nom_valide import cle_de
from app.utils.rapprochement_noms import _cle_de_nom

COPROPRIETAIRES = (TypeLien.propriétaire, TypeLien.bailleur)

#: Les profils dont le lien peut n'être que la copie de celui d'un autre.
_POUR_AUTRUI = (StatutUtilisateur.mandataire, StatutUtilisateur.aidant)

Ligne = tuple[UserLot, Utilisateur]


def _peut_etre_pour_autrui(lien: UserLot, compte: Utilisateur) -> bool:
    return compte.statut in _POUR_AUTRUI or lien.delegation_id is not None


@dataclass
class AccesTiers:
    """L'accès au lot de quelqu'un qui n'est ni vendeur, ni acheteur."""

    lien: UserLot
    compte: Utilisateur
    #: Le conseil doit dire pour qui.
    demande: bool = False
    #: C'était pour le vendeur : il s'éteint avec la vente. `None` : la réponse manque.
    fin: Optional[bool] = None
    #: Les vendeurs auxquels il est relié.
    vendeurs: set[int] = field(default_factory=set)
    #: La personne aidée reste locataire du lot : l'accès ne s'éteint pas, il devient le sien.
    suit: bool = False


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
    pour_soi = {lien.lot_id for lien, compte in lignes if not _peut_etre_pour_autrui(lien, compte)}
    return {
        lien.id
        for lien, compte in lignes
        if _peut_etre_pour_autrui(lien, compte) and lien.lot_id in pour_soi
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

    def relies(
        self, compte: Utilisateur, lot_id: int, personnes: Iterable[Utilisateur]
    ) -> set[int]:
        """Ceux de `personnes` pour qui il gère ou aide."""
        dite = (_cle_de_nom(compte.nom_aide), _cle_de_nom(compte.prenom_aide))
        return {
            p.id
            for p in personnes
            if p.id != compte.id
            and (
                (compte.id, lot_id, p.id) in self.mandats
                or (compte.id, p.id) in self.delegations
                or (all(dite) and dite == cle_de(p))
            )
        }


def classer(
    session: Session,
    lot_ids: list[int],
    vendeurs: list[Utilisateur],
    acheteurs: set[int],
    reponses: dict[int, bool],
) -> tuple[dict[int, list[Utilisateur]], list[AccesTiers]]:
    """Les copropriétaires qui restent, par lot où il en reste, et l'accès de chaque tiers.

    `reponses` : `{lien: s'éteint-il ?}`. Ni vendeur ni acheteur n'est un tiers — sauf le vendeur
    qui gère, pour un autre, un second lot de la vente. L'acheteur qui gérait déjà le lot en
    devient copropriétaire par ce même lien.
    """
    ids, relations = {v.id for v in vendeurs}, _Relations(session, lot_ids)
    sur_ces_lots = col(UserLot.lot_id).in_(lot_ids)
    restants: dict[int, list[Utilisateur]] = {i: [] for i in lot_ids}
    douteux: list[tuple[bool, Ligne]] = []
    for lien, compte in liens_ouverts(session, COPROPRIETAIRES, sur_ces_lots):
        if compte.id in ids:
            continue
        if _peut_etre_pour_autrui(lien, compte):
            douteux.append((True, (lien, compte)))
        else:
            restants[lien.lot_id].append(compte)
    for ligne in liens_ouverts(session, [TypeLien.mandataire], sur_ces_lots):
        douteux.append((False, ligne))

    tiers = []
    for coproprietaire, (lien, compte) in douteux:
        if compte.id in acheteurs:
            continue
        reste = restants[lien.lot_id]
        du_vendeur = relations.relies(compte, lien.lot_id, vendeurs)
        du_restant = relations.relies(compte, lien.lot_id, reste)
        acces = AccesTiers(lien, compte, vendeurs=du_vendeur)
        if du_restant and not du_vendeur:
            acces.fin = False
        elif not coproprietaire and (not reste or (du_vendeur and not du_restant)):
            acces.fin = True
        else:
            acces.demande, acces.fin = True, reponses.get(lien.id)
        if coproprietaire and acces.fin is False:
            #  Il garde un lien de copropriétaire : le lot en a encore un.
            reste.append(compte)
        tiers.append(acces)
    return {lot_id: comptes for lot_id, comptes in restants.items() if comptes}, tiers


def faire_suivre(tiers: Iterable[AccesTiers], restent: dict[int, set[int]]) -> None:
    """`restent` : `{lot: les vendeurs qui y restent comme locataires}`. Leur aidant y garde
    l'accès : ils y vivent toujours."""
    for acces in tiers:
        ici = restent.get(acces.lien.lot_id, set())
        aide = acces.compte.statut == StatutUtilisateur.aidant
        acces.suit = bool(
            acces.fin and aide and ici and (acces.vendeurs & ici or not acces.vendeurs)
        )


__all__ = [
    "AccesTiers",
    "COPROPRIETAIRES",
    "classer",
    "copies_presumees",
    "faire_suivre",
    "liens_ouverts",
]
