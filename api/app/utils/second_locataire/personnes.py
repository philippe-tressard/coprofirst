"""Qui loue quoi aujourd'hui : une personne par compte, ou par nom saisi sur un bail (#4323)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

from sqlmodel import Session, col, select

from app.models.arrivees import ArriveeDeclaree
from app.models.bailleur import LocationBail
from app.models.core import TypeLien, UserLot, Utilisateur
from app.utils import horloge
from app.utils.arrivee_declaree import DEMARCHE_ENVOYEE
from app.utils.baux_en_cours import clause_en_attente, clause_en_place
from app.utils.lecture_unique import lue_une_fois
from app.utils.nom_du_bail import porte_ce_nom
from app.utils.nom_valide import nom_de
from app.utils.noms import cle_de_personne, nom_affiche
from app.utils.recuperer import precharger


#: Ce que l'écran des baux dit d'un locataire dont personne n'a saisi le nom (`#lib/bail`).
SANS_NOM = "Locataire non renseigné"


@dataclass
class Personne:
    """Un locataire : son compte, ou le nom qu'un bail porte ; ses baux en cours et ses lots."""

    compte: Optional[Utilisateur] = None
    baux: list[LocationBail] = field(default_factory=list)
    lots: set[int] = field(default_factory=set)
    declaree: Optional[ArriveeDeclaree] = None

    @property
    def ref(self) -> str:
        """Ce qui la désigne d'une requête à l'autre — un numéro, jamais son nom."""
        return f"compte:{self.compte.id}" if self.compte else f"bail:{min(b.id for b in self.baux)}"

    @property
    def refs(self) -> set[str]:
        """Tout ce qui la désigne : inscrite depuis, elle garde les baux qu'on lui avait saisis."""
        return {self.ref, *(f"bail:{b.id}" for b in self.baux)}

    @property
    def nom(self) -> str:
        qui = self.compte
        if qui:
            return nom_affiche(qui.prenom, qui.nom)
        return nom_affiche(self.baux[0].locataire_prenom, self.baux[0].locataire_nom) or SANS_NOM

    @property
    def famille(self) -> str:
        return nom_de(self.compte)[0] if self.compte else self.baux[0].locataire_nom or ""

    @property
    def entree(self) -> Optional[date]:
        """Son arrivée, si quelqu'un l'a dite : le bail, sinon elle-même à l'inscription."""
        dites = [b.date_entree for b in self.baux if b.date_entree]
        if not dites and self.declaree and self.declaree.emmenage and self.declaree.date_arrivee:
            dites = [self.declaree.date_arrivee]
        return min(dites, default=None)

    @property
    def connue_depuis(self) -> datetime:
        crees = [b.cree_le for b in self.baux]
        return min([*crees, self.compte.cree_le] if self.compte else crees)

    @property
    def arrivee(self) -> date:
        """À défaut d'une arrivée dite, le jour où le site l'a connue : elle était déjà là."""
        return self.entree or horloge.jour_civil(self.connue_depuis)

    @property
    def nouvel_arrivant(self) -> bool:
        return bool(
            (self.declaree and self.declaree.emmenage)
            or (self.compte and self.compte.demarche_arrivant == DEMARCHE_ENVOYEE)
        )

    def est(self, compte: Utilisateur) -> bool:
        """C'est ce compte, ou le bail qu'on avait saisi à son nom avant qu'il s'inscrive."""
        if self.compte:
            return self.compte.id == compte.id
        return any(porte_ce_nom(b, compte) for b in self.baux)

    def baux_sur(self, lot_id: int) -> list[LocationBail]:
        return [b for b in self.baux if b.lot_id == lot_id]


def arrivees_de(session: Session, comptes: Iterable[int]) -> dict[int, ArriveeDeclaree]:
    lues = select(ArriveeDeclaree).where(col(ArriveeDeclaree.utilisateur_id).in_(list(comptes)))
    return {a.utilisateur_id: a for a in session.exec(lues).all()}


def _baux_en_place(session: Session) -> tuple[list[LocationBail], set[tuple[int, int]]]:
    """Les baux dont le locataire reste ; et `(compte, lot)` de ceux dont la sortie est écrite."""
    restent, partent = [], set()
    for bail in session.exec(
        select(LocationBail).where(clause_en_place()).order_by(col(LocationBail.id))
    ).all():
        if bail.date_sortie_reelle is None:
            restent.append(bail)
        elif bail.locataire_id:
            partent.add((bail.locataire_id, bail.lot_id))
    return restent, partent


def _liens_de_locataire(session: Session) -> list[tuple[int, Utilisateur]]:
    """`(lot, compte)` — hors la copie que reçoit un aidant (`utils/lots_delegues`)."""
    return list(
        session.exec(
            select(UserLot.lot_id, Utilisateur)
            .join(Utilisateur, col(Utilisateur.id) == col(UserLot.user_id))
            .where(
                UserLot.type_lien == TypeLien.locataire,
                col(UserLot.actif).is_(True),
                col(UserLot.delegation_id).is_(None),
                col(Utilisateur.actif).is_(True),
            )
            .order_by(col(UserLot.id))
        ).all()
    )


@lue_une_fois
def locataires_en_place(session: Session) -> list[Personne]:
    """Chaque personne qui loue un lot aujourd'hui, sans départ enregistré."""
    baux, partent = _baux_en_place(session)
    liens = [(lot, c) for lot, c in _liens_de_locataire(session) if (c.id, lot) not in partent]
    comptes = {c.id: c for _, c in liens} | {
        c.id: c
        for c in precharger(session, Utilisateur, {b.locataire_id for b in baux if b.locataire_id})
    }
    arrivees = arrivees_de(session, comptes)
    inscrits = {i: Personne(compte=c, declaree=arrivees.get(i)) for i, c in comptes.items()}
    for lot_id, compte in liens:
        inscrits[compte.id].lots.add(lot_id)
    for bail in baux:
        if bail.locataire_id:
            inscrits[bail.locataire_id].baux.append(bail)
            inscrits[bail.locataire_id].lots.add(bail.lot_id)

    saisis: dict[str, Personne] = {}
    for bail in baux:
        if bail.locataire_id:
            continue
        elle = next(
            (
                p
                for p in inscrits.values()
                if bail.lot_id in p.lots and porte_ce_nom(bail, p.compte)
            ),
            None,
        )
        if elle is None:
            nom = cle_de_personne(nom_affiche(bail.locataire_prenom, bail.locataire_nom))
            elle = saisis.setdefault(nom or f"bail:{bail.id}", Personne())
        elle.baux.append(bail)
        elle.lots.add(bail.lot_id)
    return [*inscrits.values(), *saisis.values()]


def _par_bail(session: Session, lot_ids: Iterable[int], clause) -> list[Personne]:
    baux = session.exec(
        select(LocationBail)
        .where(clause, col(LocationBail.lot_id).in_(list(lot_ids)))
        .order_by(col(LocationBail.id))
    ).all()
    comptes = {
        c.id: c
        for c in precharger(session, Utilisateur, {b.locataire_id for b in baux if b.locataire_id})
    }
    return [Personne(comptes.get(b.locataire_id), [b], {b.lot_id}) for b in baux]


def locataires_attendus(session: Session, lot_ids: Iterable[int]) -> list[Personne]:
    """Ceux dont le bail, sur ces lots, attend le départ du précédent."""
    return _par_bail(session, lot_ids, clause_en_attente())


def habitants(session: Session, lot_ids: Iterable[int]) -> list[Personne]:
    """Ceux qui vivent là ce jour, lien par lien et bail par bail — un partant compris : il y est
    jusqu'à sa sortie (`locataires_en_place`, lui, ne le compte plus)."""
    ids = set(lot_ids)
    liens = [Personne(c, [], {i}) for i, c in _liens_de_locataire(session) if i in ids]
    return [*liens, *_par_bail(session, ids, clause_en_place())]


__all__ = [
    "SANS_NOM",
    "Personne",
    "arrivees_de",
    "habitants",
    "locataires_attendus",
    "locataires_en_place",
]
