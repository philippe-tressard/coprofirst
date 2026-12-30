"""Ce que « Remplacer » efface sans que le fichier sache le redire : le LOT d'une ligne (#4086).

L'import retrouve un lot par son bâtiment et son numéro. Deux lots ne s'y retrouvent pas :

- une **cave** que l'acte situe ailleurs que chez son propriétaire : l'import la cherche dans
  le bâtiment du logement ;
- une **place** dont le numéro existe deux fois : aucune n'est devinée.

Leur lien ne vivait que dans la ligne effacée. Perdu, la résolution créait un second lot.

## La règle

Une rangée du fichier REPREND le lot d'une ligne effacée quand elle désigne le même lot ET le
même copropriétaire. Le numéro seul ne suffit jamais : le lien donne accès au lot, à ses badges
et à ses documents. Une cave reconnue mais dite à un autre copropriétaire garde sa ligne
d'avant, et l'import la signale.

Tout le reste se repose depuis le fichier, comme avant (#824) : une ligne absente du classeur
disparaît, et un lot que le fichier désigne sans ambiguïté se retrouve par lui.

🔒 `tests/test_import_lots_remplacer.py`.
"""

from __future__ import annotations

from typing import Iterable, NamedTuple, Optional

from sqlmodel import Session, select

from app.models.core import Lot, LotImport, TypeLot
from app.utils.coproprietaires_exportes import coproprietaires_par_lot, lignes_situees
from app.utils.import_xlsx import normaliser
from app.utils.resolution_lots import emplacement, index_des_lots, lot_a


class Rangee(NamedTuple):
    """Une rangée du classeur, lue."""

    rang: int
    #: Le bâtiment que la règle de l'import lui donne, et celui qu'écrit la colonne A.
    batiment_retenu: Optional[int]
    batiment_ecrit: Optional[int]
    numero: str
    type_raw: str
    etage_raw: Optional[str]
    no_coproprietaire: Optional[str]
    nom_coproprietaire: Optional[str]
    est_cave: bool

    @property
    def emplacement(self) -> tuple[Optional[int], str]:
        return emplacement(self.batiment_retenu, self.numero)


class LigneEffacee(NamedTuple):
    """Une ligne que « Remplacer » efface, et le lot qu'elle portait."""

    champs: dict
    lot: tuple[Optional[int], str]
    est_cave: bool
    #: Ses noms possibles dans un fichier : celui d'origine, et celui que l'export écrit.
    noms: frozenset[str]

    @property
    def emplacement(self) -> tuple[Optional[int], str]:
        return emplacement(self.champs["batiment_id"], self.champs["numero"])

    def meme_coproprietaire(self, rangee: Rangee) -> bool:
        numero = self.champs["no_coproprietaire"]
        if numero and rangee.no_coproprietaire:
            return numero == rangee.no_coproprietaire
        return normaliser(rangee.nom_coproprietaire or "") in self.noms

    def ligne(self) -> LotImport:
        return LotImport(**self.champs)


def lignes_a_effacer(session: Session, statuts: Iterable) -> list[LigneEffacee]:
    """Les lignes de ces statuts qui portent un lot — à relever AVANT la purge."""
    lignes = session.exec(
        select(LotImport, Lot)
        .join(Lot, Lot.id == LotImport.lot_id)
        .where(LotImport.statut.in_(list(statuts)))
        .order_by(LotImport.id)
    ).all()
    if not lignes:
        return []
    exportes = coproprietaires_par_lot(session, lignes_situees(session))
    return [
        LigneEffacee(
            champs=ligne.model_dump(exclude={"id"}),
            lot=emplacement(lot.batiment_id, lot.numero),
            est_cave=lot.type == TypeLot.cave,
            noms=frozenset(
                normaliser(nom or "")
                for nom in (
                    ligne.nom_coproprietaire,
                    exportes[lot.id].nom if lot.id in exportes else None,
                )
                #  Un nom effacé (deux ans) ne vaut que face à une rangée sans nom.
                if nom or not (ligne.nom_coproprietaire or ligne.no_coproprietaire)
            ),
        )
        for ligne, lot in lignes
    ]


class Reprise(NamedTuple):
    #: `{rang de la rangée: la ligne dont elle reprend le lot}`.
    reprises: dict[int, LigneEffacee]
    #: `{rang de la rangée: la cave qu'elle désigne, dite à un autre copropriétaire}`.
    contestees: dict[int, LigneEffacee]


def reprendre(session: Session, effacees: list[LigneEffacee], rangees: list[Rangee]) -> Reprise:
    """Ce que chaque rangée reprend. Décidé pour TOUT le fichier avant d'écrire : deux places
    du même numéro partagent leur emplacement, et celle qui portait le lien doit le garder."""
    sortie = Reprise({}, {})
    if not effacees:
        return sortie
    connus = index_des_lots(session)
    libres = list(effacees)

    def prendre(rangee: Rangee, vaut) -> bool:
        for ligne in libres:
            if vaut(ligne) and ligne.meme_coproprietaire(rangee):
                libres.remove(ligne)
                sortie.reprises[rangee.rang] = ligne
                return True
        return False

    for r in rangees:
        #  Une cave écrite par l'export : la colonne A dit son vrai bâtiment.
        ecrit = emplacement(r.batiment_ecrit, r.numero)
        if r.est_cave and prendre(r, lambda li: li.est_cave and li.lot == ecrit):
            continue
        #  Une cave se cherche AVANT le lot que son emplacement désigne : ce bâtiment est
        #  déduit du logement, et la cave qui s'y trouve peut être celle d'un voisin.
        if r.est_cave or lot_a(connus, r.batiment_retenu, r.numero) is None:
            prendre(r, lambda li: li.emplacement == r.emplacement)

    for r in rangees:
        if not r.est_cave or r.rang in sortie.reprises:
            continue
        if lot_a(connus, r.batiment_retenu, r.numero) is not None:
            continue
        ecrit = emplacement(r.batiment_ecrit, r.numero)
        for ligne in libres:
            if ligne.est_cave and (ligne.lot == ecrit or ligne.emplacement == r.emplacement):
                libres.remove(ligne)
                sortie.contestees[r.rang] = ligne
                break
    return sortie


__all__ = ["LigneEffacee", "Rangee", "Reprise", "lignes_a_effacer", "reprendre"]
