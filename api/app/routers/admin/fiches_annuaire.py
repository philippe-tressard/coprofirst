"""Les personnes SANS compte, réunies par leur nom — qui elles sont, et ce qui les nomme.

Un locataire que seul un bail en cours décrit, un copropriétaire que seul le fichier des
lots nomme : l'application ne tient aucune ligne pour eux. Cet annuaire les lit dans ce qui
les nomme, une fois pour la recherche et pour les fiches : deux lectures de « qui est sans
compte ? » ouvriraient une fiche que la recherche ne montre pas.

- **la même personne** : le même nom complet, à la casse et aux accents près
  (`noms.cle_de_personne`, #3921) ;
- **sa référence** : ce qui la nomme — `bail-12`, `fichier-34` (un lot) —, jamais son nom,
  qui n'a rien à faire dans une adresse ni dans un journal. Chaque référence d'une personne
  ouvre la même fiche ; elle cesse de répondre le jour où la personne s'inscrit.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from typing import NamedTuple

from sqlmodel import Session, select

from app.models.bailleur import LocationBail, StatutBail
from app.models.copropriete import Lot
from app.models.core import UserLot, Utilisateur
from app.utils.acces_constats import cle_de_lot
from app.utils.baux_en_cours import baux_en_cours
from app.utils.comptes import condition_hors_comptes_techniques
from app.utils.lot_des_imports import nom_du_fichier_par_lot
from app.utils.noms import (
    cle_de_personne,
    nom_affiche,
    nom_du_fichier_affiche,
    personne_du_fichier,
)
from app.utils.resolution_lots import TYPES_COPROPRIETAIRES

#: D'où vient ce qu'on sait d'une personne sans compte (`PersonneLiee.source`).
BAIL, FICHIER = "bail", "fichier"

#: La forme d'une référence, que la route exige.
MOTIF_REFERENCE = rf"^({BAIL}|{FICHIER})-[0-9]{{1,9}}$"


def reference_du_bail(bail: LocationBail) -> str | None:
    """La référence du locataire sans compte de ce bail — `None` s'il n'ouvre aucune fiche :
    un compte, un bail sans nom, un bail terminé."""
    nomme = bail.locataire_nom or bail.locataire_prenom
    if bail.locataire_id or not nomme or bail.statut == StatutBail.termine:
        return None
    return f"{BAIL}-{bail.id}"


def reference_du_fichier(lot_id: int) -> str:
    return f"{FICHIER}-{lot_id}"


class Mention(NamedTuple):
    """Un lot qui nomme une personne sans compte, et à quel titre."""

    reference: str
    lot: Lot
    lien: str
    source: str
    nom: str
    #: `(prénom, nom)` par lequel elle se classe (`cle_de_classement`).
    personne: tuple[str | None, str | None]
    bail: LocationBail | None = None


class Annuaire:
    """Les personnes sans compte de la copropriété, par nom — leurs lots dans l'ordre."""

    def __init__(
        self,
        lots: Iterable[Lot],
        baux_du_lot: dict[int, list[LocationBail]],
        noms_du_fichier: dict[int, str],
        lots_a_coproprietaire: set[int],
    ):
        self._baux = baux_du_lot
        self._fichier = noms_du_fichier
        self._inscrits = lots_a_coproprietaire
        self.par_cle: dict[str, list[Mention]] = defaultdict(list)
        self._cles: dict[str, str] = {}
        for lot in sorted(lots, key=lambda lot: cle_de_lot(lot.numero)):
            for mention in self.du_lot(lot):
                cle = cle_de_personne(mention.nom)
                self.par_cle[cle].append(mention)
                self._cles[mention.reference] = cle

    @classmethod
    def lire(cls, session: Session, par_admin: bool) -> Annuaire:
        """L'annuaire que CE lecteur voit : un compte technique, que le conseil ne voit pas,
        ne compte pas pour un copropriétaire inscrit."""
        inscrits = (
            select(UserLot.lot_id)
            .join(Utilisateur, Utilisateur.id == UserLot.user_id)
            .where(
                UserLot.actif == True,  # noqa: E712
                UserLot.type_lien.in_(TYPES_COPROPRIETAIRES),  # type: ignore[attr-defined]
            )
        )
        if not par_admin:
            inscrits = inscrits.where(condition_hors_comptes_techniques())
        baux: dict[int, list[LocationBail]] = defaultdict(list)
        for bail in baux_en_cours(session):
            baux[bail.lot_id].append(bail)
        return cls(
            session.exec(select(Lot)).all(),
            baux,
            nom_du_fichier_par_lot(session),
            set(session.exec(inscrits).all()),
        )

    def du_lot(self, lot: Lot) -> list[Mention]:
        """Ceux que ce lot nomme sans compte : le locataire d'un bail en cours, puis le
        copropriétaire du fichier si aucun compte copropriétaire n'est lié."""
        mentions = [
            Mention(
                reference,
                lot,
                "locataire",
                BAIL,
                nom_affiche(b.locataire_prenom, b.locataire_nom),
                (b.locataire_prenom, b.locataire_nom),
                b,
            )
            for b in self._baux.get(lot.id, [])
            if (reference := reference_du_bail(b))
        ]
        if lot.id not in self._inscrits and (cellule := self._fichier.get(lot.id)):
            mentions.append(
                Mention(
                    reference_du_fichier(lot.id),
                    lot,
                    "propriétaire",
                    FICHIER,
                    nom_du_fichier_affiche(cellule),
                    personne_du_fichier(cellule),
                )
            )
        return mentions

    def personne(self, reference: str) -> list[Mention]:
        """Tout ce qui nomme la personne de cette référence — vide si elle n'en désigne plus."""
        return self.par_cle.get(self._cles.get(reference, ""), [])

    def lots_du_nom(self, nom: str) -> list[Lot]:
        """Les lots de cette personne, chacun une fois."""
        mentions = self.par_cle.get(cle_de_personne(nom), [])
        return list({m.lot.id: m.lot for m in mentions}.values())
